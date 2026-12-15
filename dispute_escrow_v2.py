# { "Depends": "py-genlayer:test" }

from genlayer import *
from dataclasses import dataclass
import json


@allow_storage
@dataclass
class Escrow:
    buyer: Address
    seller: Address
    amount: u256
    funded_amount: u256
    status: str  # AWAITING_FUNDS, FUNDED, SUBMITTED, DISPUTED, SETTLED, REFUNDED
    description: str
    work_submission: str
    dispute_reason: str
    resolution_note: str


class DisputeEscrow(gl.Contract):
    escrows: TreeMap[u256, Escrow]
    next_id: u256

    def __init__(self):
        self.next_id = u256(1)

    @gl.public.write
    def create_escrow(self, seller: str, amount: u256, description: str) -> u256:
        if amount <= u256(0):
            raise Exception("Escrow amount must be greater than zero")

        buyer_addr = gl.message.sender_address
        seller_addr = Address(seller)

        if buyer_addr == seller_addr:
            raise Exception("Buyer and seller cannot be the same address")

        escrow_id = self.next_id
        self.next_id = escrow_id + u256(1)

        self.escrows[escrow_id] = Escrow(
            buyer=buyer_addr,
            seller=seller_addr,
            amount=amount,
            funded_amount=u256(0),
            status="AWAITING_FUNDS",
            description=description,
            work_submission="",
            dispute_reason="",
            resolution_note="",
        )
        return escrow_id

    @gl.public.write.payable
    def fund_escrow(self, escrow_id: u256):
        if escrow_id not in self.escrows:
            raise Exception("Escrow not found")

        escrow = self.escrows[escrow_id]

        if escrow.status != "AWAITING_FUNDS":
            raise Exception("Escrow is not awaiting funds")

        if gl.message.sender_address != escrow.buyer:
            raise Exception("Only the assigned buyer can fund this escrow")

        deposit = gl.message.value
        if deposit != escrow.amount:
            raise Exception("Deposit value must strictly match the escrow amount")

        escrow.funded_amount = deposit
        escrow.status = "FUNDED"
        self.escrows[escrow_id] = escrow

    @gl.public.write
    def submit_work(self, escrow_id: u256, work_proof: str):
        if escrow_id not in self.escrows:
            raise Exception("Escrow not found")

        escrow = self.escrows[escrow_id]

        if gl.message.sender_address != escrow.seller:
            raise Exception("Only the assigned seller can submit work")

        if escrow.status != "FUNDED" or escrow.funded_amount != escrow.amount:
            raise Exception("Cannot submit work on an unfunded escrow")

        if not work_proof.strip():
            raise Exception("Work submission proof cannot be empty")

        escrow.work_submission = work_proof
        escrow.status = "SUBMITTED"
        self.escrows[escrow_id] = escrow

    @gl.public.write
    def approve(self, escrow_id: u256):
        if escrow_id not in self.escrows:
            raise Exception("Escrow not found")

        escrow = self.escrows[escrow_id]

        if gl.message.sender_address != escrow.buyer:
            raise Exception("Only the buyer can approve and release funds")

        if escrow.status != "SUBMITTED":
            raise Exception("Escrow must be in SUBMITTED state to approve")

        if escrow.funded_amount != escrow.amount or escrow.funded_amount <= u256(0):
            raise Exception("Escrow is not properly funded; settlement blocked")

        # Checks-Effects-Interactions: State aur balance transfer se pehle update karein
        payout = escrow.funded_amount
        seller_addr = escrow.seller

        escrow.funded_amount = u256(0)
        escrow.status = "SETTLED"
        escrow.resolution_note = "Approved by buyer; full payout transferred to seller."
        self.escrows[escrow_id] = escrow

        # Actual on-chain transfer
        gl.transfer(seller_addr, payout)

    @gl.public.write
    def open_dispute(self, escrow_id: u256, reason: str):
        if escrow_id not in self.escrows:
            raise Exception("Escrow not found")

        escrow = self.escrows[escrow_id]
        sender = gl.message.sender_address

        if sender != escrow.buyer and sender != escrow.seller:
            raise Exception("Only buyer or seller can open a dispute")

        if escrow.status != "SUBMITTED" or escrow.funded_amount != escrow.amount:
            raise Exception("Dispute can only be opened on a funded, submitted escrow")

        escrow.dispute_reason = reason
        escrow.status = "DISPUTED"
        self.escrows[escrow_id] = escrow

    @gl.public.write
    def resolve_dispute(self, escrow_id: u256):
        if escrow_id not in self.escrows:
            raise Exception("Escrow not found")

        escrow = self.escrows[escrow_id]

        if escrow.status != "DISPUTED":
            raise Exception("Escrow is not in DISPUTED state")

        if escrow.funded_amount != escrow.amount or escrow.funded_amount <= u256(0):
            raise Exception("Escrow lacks locked funds for dispute settlement")

        prompt = f"""
You are a neutral dispute arbiter for a freelance/service escrow contract.
Evaluate whether the submitted work fulfills the agreed description.

Escrow Description: {escrow.description}
Seller Work Submission: {escrow.work_submission}
Dispute Reason: {escrow.dispute_reason}

Respond strictly in valid JSON with this exact format:
{{"winner": "SELLER" or "BUYER", "reason": "short explanation"}}
"""

        def evaluate() -> str:
            return gl.nondet.exec_prompt(prompt)

        raw_result = gl.eq_principle.prompt_non_comparative(
            evaluate,
            task="Judge the escrow dispute and decide whether SELLER or BUYER is entitled to the locked funds.",
            criteria="Response must be valid JSON containing 'winner' ('SELLER' or 'BUYER') and 'reason'.",
        )

        cleaned = raw_result.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]

        verdict = json.loads(cleaned.strip())
        winner = str(verdict.get("winner", "")).upper()
        reason = str(verdict.get("reason", "Resolved via GenLayer equivalence principle"))

        payout = escrow.funded_amount
        escrow.funded_amount = u256(0)
        escrow.resolution_note = reason

        if winner == "SELLER":
            escrow.status = "SETTLED"
            recipient = escrow.seller
        elif winner == "BUYER":
            escrow.status = "REFUNDED"
            recipient = escrow.buyer
        else:
            raise Exception("Invalid arbiter verdict; must be SELLER or BUYER")

        self.escrows[escrow_id] = escrow

        # Actual fund transfer to the entitled party
        gl.transfer(recipient, payout)

    @gl.public.view
    def get_escrow(self, escrow_id: u256) -> dict:
        if escrow_id not in self.escrows:
            raise Exception("Escrow not found")

        e = self.escrows[escrow_id]
        return {
            "id": int(escrow_id),
            "buyer": str(e.buyer),
            "seller": str(e.seller),
            "amount": int(e.amount),
            "funded_amount": int(e.funded_amount),
            "status": e.status,
            "description": e.description,
            "work_submission": e.work_submission,
            "dispute_reason": e.dispute_reason,
            "resolution_note": e.resolution_note,
        }
