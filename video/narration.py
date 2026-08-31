"""Narration script and slide definitions for the five minute walkthrough.

Kept as data so the same timings can carry either the generated scratch track or
a re-recorded human track. `text` is what gets spoken; `slide` is what is on
screen while it is spoken.
"""

SEGMENTS = [
    dict(
        id="01_problem",
        slide=dict(kicker="the problem", eyebrow="micro1 frontier engineering challenge 2026", kind="title", title="killcount",
                   sub="Are these tests worth anything?",
                   foot="Mutation guided test generation  ·  micro1 Frontier Engineering Challenge 2026"),
        text="So you join a team and there is some module sitting there with no tests on it. Before you "
             "change anything you need a suite around it. Easiest thing now is to ask a model, and it gives "
             "you a test file, everything passes, coverage goes up and you close the ticket. But nobody can "
             "actually tell you whether those tests are doing anything.",
    ),
    dict(
        id="02_baseline",
        slide=dict(kicker="baseline", eyebrow="step 01", kind="stat", title="One prompt. What everyone does today.",
                   stats=[("tests written", "48"), ("assertions", "60"), ("line coverage", "100%")],
                   note="By the number every team already tracks, this module is completely tested."),
        text="This is what one prompt gave us across twelve modules. Around forty eight tests per module, and "
             "hundred percent line coverage on almost all of them. So going by coverage, which is what most "
             "teams track, this code is fully tested. Let us check that properly.",
    ),
    dict(
        id="03_oracle",
        slide=dict(kicker="the oracle", eyebrow="step 02", kind="stat", title="666 faults, injected one at a time",
                   stats=[("faults injected", "666"), ("detected", "605"), ("SURVIVED", "61")],
                   note="Coverage was at 100%. It had nothing to say about any of these.",
                   alert=True),
        text="What killcount does is inject six hundred and sixty six faults, one line each, across those "
             "twelve modules. Each fault goes in alone and the suite runs against it. If the suite still "
             "passes then that fault survived, which means the behaviour was never really being checked. "
             "Sixty one survived here. Coverage was showing hundred percent the whole time and it said "
             "nothing about any of this.",
    ),
    dict(
        id="04_agent",
        slide=dict(kicker="the agent", eyebrow="step 03", kind="terminal", title="Give the agent the faults it missed",
                   lines=[
                       ("submission 1", "87.5%", "9 still surviving"),
                       ("submission 2", "91.7%", "6 still surviving"),
                   ],
                   note="Ten of twelve modules converge in two rounds."),
        text="So now we give the agent the faults its own suite missed. It submits, sees what survived, "
             "writes tests for those specific things, submits again. The point is this information does not "
             "exist unless you run the tool. The model cannot read its own test file and work out which "
             "faults would get through. Most modules finish in two rounds only.",
    ),
    dict(
        id="05_attribution",
        slide=dict(kicker="attribution", eyebrow="step 04", kind="bars", title="Where the gain comes from",
                   bars=[("one prompt", 91.5, False),
                         ("6 tries, no oracle", 91.2, False),
                         ("6 tries, with the oracle", 94.5, True)],
                   note="Six retries with nothing to aim at bought nothing at all."),
        text="Now here is the thing I wanted to be sure about. The agent is doing two things differently from "
             "a single prompt. It gets six attempts, and it also sees the survivors. So we ran a control "
             "which gets the six attempts but no survivor information at all. That came out at ninety one "
             "point two. Single prompt was ninety one point five. So six retries with nothing to aim at did "
             "not help even slightly. It is the feedback doing the work here, not the retrying.",
    ),
    dict(
        id="06_ceiling",
        slide=dict(kicker="the ceiling", eyebrow="step 05", kind="stat", title="What the score can actually reach",
                   stats=[("no witness found", "16"), ("need absurd input", "17"),
                          ("a person would write", "4")],
                   note="Against the 633 reachable faults, the agent is at 99.4%."),
        text="Ninety four point five sounds like there is five percent still left. Not really. Every survivor "
             "that was left went through a witness search, where the model has to propose an input that "
             "separates the two versions, and that input only counts if it actually separates them when you "
             "run it. Sixteen of them, nothing worked. Another seventeen you can only kill by passing a float "
             "or a negative page size, which is not a test anybody should be writing. Four are the kind a "
             "normal person would write. So against the six hundred and thirty three that are actually "
             "reachable, the agent is at ninety nine point four.",
    ),
    dict(
        id="07_removed",
        slide=dict(kicker="removed experiment", eyebrow="step 06", kind="compare", title="The experiment I got wrong",
                   rows=[("survivors as diffs", "94.5%", "0 of 3 bugs ratified", "$4.30"),
                         ("survivors as line numbers", "95.5%", "2 of 3 bugs ratified", "$8.16")],
                   note="The higher scoring arm is the one that wrote the bugs in."),
        text="Now this one I got wrong. I had assumed that showing the agent what each fault changed would "
             "beat just giving it line numbers, and I had already written that into the README before testing "
             "it. Then I tested it. Line numbers scored higher. Ninety five point five against ninety four "
             "point five. Cost was almost double also. But the real problem is the other column. That line "
             "number version wrote two of the three planted bugs into its test suite as if they were correct "
             "behaviour. The diff version wrote none of them.",
    ),
    dict(
        id="08_hottake",
        slide=dict(kicker="hot take", eyebrow="the finding", kind="code", title="The change that improved the score made the tests wrong",
                   code=["assert pagination.total_pages(10, 10) == 2",
                         "assert pagination.total_pages(20, 10) == 3"],
                   note="The docstring says twenty items at ten per page is two pages."),
        text="So mutation score is telling you whether the tests pin the behaviour down. It is not telling "
             "you whether that behaviour is right. Those are two different questions. Take one paragraph out "
             "of the prompt and the same model writes this. Twenty items at ten per page, and the docstring "
             "itself says two pages. Now that assertion is the spec. Next person who fixes the function will "
             "see a red test and undo their own correct fix. And the arm that scored better on the oracle is "
             "the one doing this more.",
    ),
    dict(
        id="09_close",
        slide=dict(kicker="reproduce", eyebrow="reproducibility", kind="title", title="Reproduces in one command",
                   sub="make setup  ·  make eval  ·  make report  ·  make verify",
                   foot="666 faults frozen in a committed manifest  ·  every claim cross checked against the run data"),
        text="All of this runs from a clean machine. The fault set is frozen and committed so the denominator "
             "cannot shift, every number in the README is cross checked against the run data, and the agent "
             "traces are all on disk as they happened.",
    ),
]
