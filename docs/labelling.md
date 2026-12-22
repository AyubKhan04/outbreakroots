# How the labelling works

`python -m pipeline.label` gives each comment three labels: setting, suspected
source and lab confirmed. [labels.md](labels.md) defines them. The language model
runs on GitHub's free machine or your own computer through
[Ollama](https://ollama.com), so no comment is sent to a paid service.

1. The model gets the same definitions that the 200 test comments were labelled with.
2. It is shown the five most similar test comments and their labels.
3. For each label it first copies the words that support it, then picks a label
   from the fixed list.
4. **Evidence check**: the copied words must be in the comment. If they are not,
   confidence is set to 0.
5. **Confidence** is the probability the model gave to the label it wrote. It is
   not a promise that the label is right. The accuracy check shows how often
   labels are right at each level of confidence.

Comment text is data only. The prompt says so, the comment is quoted so that it
cannot end its own quotation, and any answer outside the fixed list is refused.
The model has no tools and can only fill in the labels.

## Facts read by fixed rules

`python -m pipeline.facts` reads samples taken, health camps, chlorination, age
range and the germ found. Reports word these in nearly the same way each time, so
rules are faster and easier to check than a model.

- Germs count only when found in patients, not in water or food.
- A sample of an unnamed kind counts as a patient sample if it was positive for a
  listed germ.
- "Not found" means that the comment does not say so in words the rules know. It
  does not mean that it did not happen.
- Age ranges given in months, or as "below 15 years", are left empty.

## Labels read by fixed rules

`pipeline/rules.py` gives the same three labels with fixed rules, as a second
opinion on the model. The rules were written while looking at the 200 test comments,
so their agreement with those says little. The fair test was the first run on 60
other comments, which Claude labelled before the rules saw them:

| Label | Agreed with Claude |
|---|---|
| Setting | 57 of 60 |
| Suspected source | 58 of 60 |
| Lab confirmed | 53 of 60 |

The mistakes found there have since been fixed, so those 60, in
`data/gold_extra_labels.csv`, no longer count as unseen either.

## Choosing the model

Three small models were tried on 30 comments that are not in the test
set. This was a look by eye, not a measurement.

- `qwen3.5:2b` (the default) named most settings and patient results correctly,
  at about 11 seconds a comment. It often misses water as a source when the comment
  only says that water samples were unfit.
- `qwen3.5:4b` was better at water in the first trial, and slower.
- `granite4.1:3b` often called a village name a setting, and was too sure of itself.

At this speed the whole dataset takes about 14 hours, so GitHub splits it
between four free machines.

## Measuring accuracy

`python -m pipeline.accuracy` labels each of the 200 test comments with and
without examples, and writes `accuracy.md`. Claude labelled the test comments, not
a person, so the scores show [agreement with Claude](labels.md#who-labelled-the-200-test-comments).
When a comment is tested, its own label is never among its examples. Run it again whenever the model or prompt changes.

The **Label** workflow on the Actions tab runs either step on GitHub.
