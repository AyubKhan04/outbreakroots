# Label definitions

Draft. These may change while the 200 test comments are labelled by hand.

The rule behind every label: use only what the comment says. If it does not say,
the label is "Unknown" or "Not stated".

## Labels tested by hand

**Setting**: where, or at what event, people fell ill.

| Setting | Use it when |
|---|---|
| Wedding | Any marriage event, including a pre-wedding meal |
| Religious gathering | Prasad, temple, festival, pilgrimage or any religious function |
| Funeral | Funeral or death ceremony meals |
| Community feast or function | Birthday, party, village feast, or a function whose type is not given |
| Mid-day meal | The school meal is named as the cause |
| School or anganwadi | Cases are linked to a school or anganwadi, for any disease |
| College or university | Cases are linked to a college, not one that only tested samples |
| Hostel | Hostel or residential school, even if a school or college is also named |
| Workplace or labour camp | Factory, construction site, brick kiln or labour camp |
| Hotel or restaurant | Hotel, restaurant, canteen, dhaba or food stall |
| Jail | Jail or prison |
| Care home or shelter | Old age home, orphanage or shelter |
| Household | Cases are in one family or home, with no event named |
| Other | A clear setting that is not in this list |
| Unknown | Only a village, ward or health centre is named |

**Suspected source**: Food, Water, Food and water, Other, or Not stated. Water
counts when the comment blames it or says samples were contaminated or unfit, not
when samples were only collected.

**Lab confirmed**: Yes if at least one patient sample was positive, No if patient
samples were tested and none was positive, otherwise Not stated.

## Labels not tested by hand

Samples collected, germ found, health camp, chlorination and age range appear as
plain words in the comment, so [fixed rules](labelling.md#facts-read-by-fixed-rules)
read them into `data/facts.csv`. Affected group, such as students or labourers,
is planned.

## How the 200 comments were chosen

Three quarters of the comments name no setting, so a plain random sample would
hold very few weddings or funerals. Comments were drawn from groups found by
keyword, plus 60 at random from the rest. `data/gold_sample.csv` lists each
comment's group and the group's size, so that accuracy can be weighted back to
the whole dataset. The labelling sheet does not show the group.
