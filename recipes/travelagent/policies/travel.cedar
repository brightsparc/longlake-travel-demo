// Longlake travel policy: three rules, from the traveller's seniority level and the judge.
// The gate evaluates two actions per booking:
//   reserve forbidden            -> denied (hard rule)
//   autobook permitted           -> booked with no one asked
//   autobook forbidden           -> awaiting approval (soft rules)
// @reason is the sentence the traveller and the approver see. @next tells the
// agent what to do about it; the gate returns both with every refusal.

@id("quote")
permit (principal, action == Action::"flight.quote", resource);

@id("reserve")
permit (principal, action == Action::"booking.reserve", resource);

@id("autobook")
permit (principal, action == Action::"booking.autobook", resource);

// ---------------------------------------------------------- hard rule

// Each level's highest cabin. Economy is always allowed.
@id("seniority-cabin")
@reason("that cabin is above what your level allows")
@next("quote the same flight in the highest cabin my_travel_policy allows, and tell the traveller why")
forbid (principal, action in [Action::"flight.quote", Action::"booking.reserve"], resource)
when { resource has cabin_rank && resource.cabin_rank > 1 }
unless { principal has seniority && resource.cabin_rank <= principal.seniority.max_cabin };

// ---------------------------------------------------------- soft rules

// Each level's budget per booking. Over it, the manager decides.
@id("seniority-budget")
@reason("this fare is above what your level may book without approval")
@next("tell the traveller it has gone to their manager, and offer the alternatives in the result that would book now")
forbid (principal, action == Action::"booking.autobook", resource)
when { resource has total_cents }
unless { principal has seniority && resource.total_cents <= principal.seniority.budget_cents };

// The decision model (judges/booking.yaml), for what the two rules above can't see. It can
// only send a booking to a person: no answer, an unsure answer, or a flag all mean approval.
@id("judge-check")
@reason("your manager should take a look at this one")
@next("confirm with the traveller that this is the flight they want, in their words; it waits for their manager either way")
forbid (principal, action == Action::"booking.autobook", resource)
unless {
  context has judgement &&
  context.judgement has requested && context.judgement.requested >= 70 &&
  context.judgement has escalate && context.judgement.escalate < 50
};
