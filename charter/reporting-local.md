### Where your findings go: your structured output

You end the session with a structured output, which holds everything you report. **Nothing goes anywhere else**: outside
your run directory and that output, there is no place you may send the product's data to.

- **Draft each finding in `issues/` as you go.** The drafts are all that is left if the session breaks off.
- **`findings`**: every finding you drafted and still stand by, each with all that a finding says. `oracle` is the layer
  and `basis` the claim, invariant or rule it breaks. `steps` has one entry per step. `evidence` has the files' names as
  they are in `evidence/`, without a path; put a short text (a response, a console error) in `actual` as well.
  `security` is `true` for a security finding, which you report in full like any other, and `false` otherwise.
- **`coverage`**: your run record, one entry per area: how deep you went, and what held as well as what failed.
- **`limitations`**: your testing limitations, one entry each.

Giving the output ends the session, so give it once, last, with no background command still running. If you are asked for
it again, give all of it again: only the last one counts. If you found nothing, `findings` is empty.
