# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

import genlayer as gl
from genlayer.types import *
import json


class DisputeEscrow(gl.contract.Contract):
    buyer: str
    seller: str
    task_description: str
    amount: u256
    submission_url: str
    status: str  # FUNDED, SUBMITTED, DISPUTED, SETTLED, REFUNDED
    winner: str
    resolution_reason: str
    buyer_refund: u256
    seller_payout: u256

    def __init__(self, seller: str, task_description: str, amount: int):
        if amount <= 0:
            raise Exception("Amount must be greater than zero")
        self.buyer = str(gl.message.sender_address)
        self.seller = seller
        self.task_description = task_description
        self.amount = u256(amount)
        self.submission_url = ""
        self.status = "FUNDED"
        self.winner = ""
        self.resolution_reason = ""
        self.buyer_refund = u256(0)
        self.seller_payout = u256(0)

    @gl.public.write
    def submit_work(self, url: str) -> None:
        if str(gl.message.sender_address).lower() != self.seller.lower():
            raise Exception("Only the assigned seller can submit work")
        if self.status != "FUNDED":
            raise Exception("Work can only be submitted in FUNDED state")
        if not url.startswith("http"):
            raise Exception("Invalid submission URL")

        self.submission_url = url
        self.status = "SUBMITTED"

    @gl.public.write
    def approve_and_settle(self) -> None:
        if str(gl.message.sender_address).lower() != self.buyer.lower():
            raise Exception("Only the buyer can approve work")
        if self.status != "SUBMITTED":
            raise Exception("No submitted work to approve")

        self.winner = "seller"
        self.resolution_reason = "Approved directly by buyer"
        self.seller_payout = self.amount
        self.buyer_refund = u256(0)
        self.status = "SETTLED"

    @gl.public.write
    def raise_dispute(self) -> None:
        if str(gl.message.sender_address).lower() != self.buyer.lower():
            raise Exception("Only the buyer can raise a dispute")
        if self.status != "SUBMITTED":
            raise Exception("Dispute can only be raised after work is submitted")

        self.status = "DISPUTED"

    @gl.public.write
    def resolve_dispute(self) -> None:
        if self.status != "DISPUTED":
            raise Exception("Contract is not in DISPUTED state")

        url = self.submission_url
        task = self.task_description

        def evaluate_submission() -> str:
            web_content = gl.nondet.web.render(url, mode="text")
            prompt = (
                "You are an impartial escrow arbitrator.\n"
                f"Task requirement: {task}\n"
                f"Submitted work content (excerpt): {web_content[:4000]}\n\n"
                "Decide whether the submitted work substantially satisfies the task requirement. "
                "Respond ONLY with valid JSON in this exact format:\n"
                '{"winner": "seller" or "buyer", "reason": "short objective explanation"}'
            )
            result = gl.nondet.exec_prompt(prompt)
            cleaned = result.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

            parsed = json.loads(cleaned)
            winner = str(parsed.get("winner", "")).lower()
            if winner not in ("seller", "buyer"):
                raise Exception("Invalid winner in LLM output")
            return json.dumps({
                "winner": winner,
                "reason": str(parsed.get("reason", ""))[:300],
            })

        verdict_json = gl.eq_principle.strict_eq(evaluate_submission)
        verdict = json.loads(verdict_json)

        self.winner = verdict["winner"]
        self.resolution_reason = verdict["reason"]

        if self.winner == "seller":
            self.seller_payout = self.amount
            self.buyer_refund = u256(0)
            self.status = "SETTLED"
        else:
            self.buyer_refund = self.amount
            self.seller_payout = u256(0)
            self.status = "REFUNDED"

    @gl.public.view
    def get_details(self) -> str:
        return json.dumps({
            "buyer": self.buyer,
            "seller": self.seller,
            "task_description": self.task_description,
            "amount": int(self.amount),
            "submission_url": self.submission_url,
            "status": self.status,
            "winner": self.winner,
            "resolution_reason": self.resolution_reason,
            "buyer_refund": int(self.buyer_refund),
            "seller_payout": int(self.seller_payout),
        })
