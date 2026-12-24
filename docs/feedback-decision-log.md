# Feedback themes: decision log

## What the tool does

Each comment is read and checked against keyword patterns for five themes: delivery, price, quality, support, and usability. A comment can carry more than one theme. A comment that matches no theme is unclear and goes to the review list.

## Rules and why they were chosen

- **Patterns, not a model.** Keyword rules are simple to read and check. Their weakness is that they miss wording they were not written for.
- **Word boundaries where a short word could match inside a longer one** (for example `\blate\b` does not match "later" or "plate").
- **Unclear is not a theme.** Comments with no match are sent to review rather than given a guessed theme.
- **Rules were written before the samples were measured.** The rules were not changed after seeing results. Changing them now, to fit the samples, would make the measurement meaningless.

## Known weak points

1. **Packaging damage.** "Packaging was damaged" is tagged quality. A person would also tag delivery. This is the one wrong assignment in the sample set.
2. **Negation.** "Not late at all" is tagged delivery, which is correct only by chance. "Not sturdy" would wrongly be tagged quality. There is no negation check yet.
3. **Wording not covered.** "Flickering" and "crashing" are not in any theme, so those comments are unclear.
4. **Sarcasm and mixed tone.** The rules read keywords only.

## Measured on the made-up sample set

| Measure | Result |
|---|---|
| Review rate | 15% |
| Exact theme match on comments not sent to review | 94.1% |
| Wrong themes accepted without review | 1 |

These figures come from 20 comments written for this project. Real customer comments will differ, so measure them before relying on the counts.
