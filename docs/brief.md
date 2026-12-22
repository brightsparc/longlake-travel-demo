## Chat Travel Agent

Objective: Build an agent that handles employee travel requests end to end in chat.
Employees start a chat with the agent to request trips, and it manages the full lifecycle:
parsing freeform requests, applying a travel policy you define, proposing or booking options,
and tracking changes across messages as plans evolve. When a disruption hits — a
cancellation or a delay — it proactively messages affected travelers with alternatives, and it
decides what to book autonomously versus what to send for approval.

Requirements
● Parse freeform trip requests and apply your defined travel policy.
● Propose or book options and manage the conversation as plans change.
● Handle a reply that changes an earlier constraint.
● Decide what to book autonomously versus what to send for approval. Include the
full approval flow if relevant.
● Proactively reach out to affected travelers when a disruption (cancellation or delay)
occurs.

Mock data
● A travel policy with at least three rules that create interesting tradeoffs — e.g., cabin
class by flight duration, per diem caps by city, or booking window requirements. Be
ready to explain why you structured the policy this way.
● A small flight inventory with enough variety to produce non-obvious choices.
