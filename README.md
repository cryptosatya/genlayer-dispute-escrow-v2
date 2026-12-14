# DisputeEscrow v2 (GenLayer Intelligent Contract)

An upgraded verifiable dispute escrow contract built on **GenLayer (v0.4.0)** with enforceable role-based permissions, an explicit escrow state machine, and strict-equality LLM arbitration.

## Key Features
- **Enforceable Permissions (`gl.message.sender_address`):** Only the `seller` can submit work, and only the `buyer` can approve work or raise a dispute.
- **Escrow Lifecycle:** `FUNDED` → `SUBMITTED` → `DISPUTED` → `SETTLED` / `REFUNDED`.
- **Direct Approval Path:** `approve_and_settle()` lets the buyer release payout directly without arbitration.
- **Verifiable Arbitration:** `resolve_dispute()` fetches the submitted URL, runs an impartial LLM evaluation under `gl.eq_principle.strict_eq`, and automatically settles `seller_payout` or `buyer_refund`.

## Deployment
- **Contract File:** `dispute_escrow_v2.py`
- **Deployed Contract:** `0x463AF06781Fc27b3B41B3e175109B461485aD174`
- **Deploy Transaction:** `https://explorer-studio.genlayer.com/tx/0xeea50e9faf7f759d01361584d9e3a80c4c574b9f96cb50da950509b4da0cec0b`
