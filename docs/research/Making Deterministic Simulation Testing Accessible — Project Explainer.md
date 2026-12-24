# Making Deterministic Simulation Testing Accessible

*Major Project Explainer — written for teammates and faculty*

Oct 18, 2026 · @Alex

**One line:** The best technique for finding distributed systems bugs takes years of expert effort to adopt — we build a tool that automatically finds what is blocking adoption in a given codebase.

## The problem

Distributed systems have a category of bug that ordinary testing cannot find.

These bugs depend on timing: a message arriving a few milliseconds late, two operations interleaving in an unusual order, a node failing at exactly the wrong moment. Run the test suite and everything passes. Deploy to production and the system corrupts data under load.

The literature describes the difficulty precisely: it is nearly impossible to build genuinely high confidence in a distributed system through conventional testing, because failures emerge in rare situations that are hard to elicit without already knowing the root cause, and the circumstances that induce a specific failure depend on non-deterministic factors such as network latency timing. Even when a failure does occur during testing, it is often impossible to reproduce reliably.

That last part is what makes these bugs so expensive. A bug you cannot reproduce is a bug you cannot fix.

**Deterministic Simulation Testing (DST)** is the technique that solves this. The entire distributed system runs inside a controlled virtual environment where every source of non-determinism is under the test harness's control — the clock, the network, the storage, thread scheduling. Faults are injected deliberately, and because everything is deterministic, **any execution can be reproduced exactly**. A bug found on run 4,218 can be replayed identically, as many times as needed, until it is understood.

## Industry is ahead of academia here

This is the unusual feature of the area, and the reason it is a good research target. DST is a proven industrial practice with very little academic literature behind it.

It was pioneered by **FoundationDB** and is now used by **TigerBeetle**, **Antithesis**, **S2**, and **Red Planet Labs**, among others. These are serious systems companies betting their correctness guarantees on the technique.

**The motivating incident:** etcd — the distributed key-value store that holds the state of every Kubernetes cluster, and therefore sits underneath a large share of cloud infrastructure — developed consistency errors in version 3.5. This triggered a significant investment in building a robustness testing framework aimed at correctness under all conditions.

And here is the sentence that defines our project. The etcd maintainers' own stated challenge: for etcd, or any open-source project, maintaining such a guarantee requires **unsustainable effort and expertise**.

**The cost of adoption, concretely:** the FoundationDB team spent **two years building their simulation framework before they started working on the database itself.**

So the situation is this. The technique works. The companies that can afford it have proven it works. And everyone else cannot adopt it, because the entry cost is measured in years of specialist effort.

That is the gap. Not the technique — the accessibility of the technique.

[Keeping the cloud afloat with DST (etcd + Antithesis)](https://antithesis.com/blog/2026/keeping-cloud-afloat/) · [Testing distributed systems — curated resources](https://github.com/asatarin/testing-distributed-systems)

## The specific pain point we target

A published engineering account from **S2**, a storage company, describes the exact failure mode our tool addresses.

They adopted DST for their async Rust system. They got simulations running. And then, as they dug deeper, they discovered the simulations **were not actually deterministic**. They saw failures in CI that they could not reproduce on their own machines — and in some cases, runs on the same platform diverged from each other.

So they went looking for what they had failed to control. Reading TRACE-level logs, all kinds of differences stood out. One of the culprits they name: **timestamps in HTTP packets.**

That detail is the whole problem in miniature. A single stray clock read, buried deep in a dependency, silently destroys determinism across the entire system. And nothing tells you it is there. You discover it by reading trace logs line by line, comparing two runs by hand, hunting for where they first diverged.

This is the real barrier to DST adoption. It is not that the concept is hard to understand — the concept is simple. It is that making an existing codebase genuinely deterministic is a manual archaeology exercise with no tooling and no feedback.

**That is what we automate.**

[Deterministic simulation testing for async Rust — S2](https://s2.dev/blog/dst)

## What we will build

A tool that tells a developer, automatically, why their system is not deterministic and where to look.

Note what we are **not** building: a full DST framework. FoundationDB spent two years on that. We are building the thing that makes adopting one tractable.

### Part 1 — Non-determinism detection

Static analysis plus runtime instrumentation to find every construct in a codebase that can make two identical runs behave differently.

The categories we target:

- Direct clock reads — any call that asks the system what time it is
- Unseeded randomness, including in transitive dependencies
- Hash iteration order, where map or set traversal order is not guaranteed
- Thread and task scheduling dependencies
- Filesystem ordering assumptions, such as directory listing order
- Network timing assumptions and timeout-driven logic
- Process and memory addresses leaking into logic or logs

The output is a ranked report: file, line, category, and why it breaks determinism.

### Part 2 — Divergence localization

This part directly solves the S2 problem.

Run the same workload twice, record execution traces, and compare them to identify the **exact first point where the two runs diverged**. Rather than reading trace logs by hand, the developer gets a precise answer: here is the operation where run A and run B stopped agreeing.

This turns days of manual log archaeology into a single command.

### Part 3 — Validation on a real system

Take an existing open-source distributed system that was never designed for DST. Run our tool. Fix what it reports. Then measure whether the system actually became deterministic.

| What we measure | Why it matters |
| --- | --- |
| Non-determinism sources detected, by category | Coverage of the detection |
| False positives among reported sources | Whether developers can trust the report |
| Runs reproducing identically before vs after fixes | Whether determinism was actually achieved |
| Manual effort compared to the documented baseline | The accessibility claim, quantified |

**Possible bonus result:** if the system becomes deterministic enough to run DST properly, we may find real consistency bugs in it. That would be an additional contribution rather than something the project depends on.

## Questions we expect, and our answers

**"Isn't this just a linter?"**

Part 1 resembles one, deliberately — static detection of known-bad patterns is a solved shape and we should not reinvent it. Part 2 is not a linter at all: comparing two execution traces to localise the first divergence is dynamic analysis, and it is the part that addresses the documented pain.

**"Why hasn't someone built this already?"**

This is the question we most want asked, because the answer is the argument for the project. DST grew inside a handful of companies that each built bespoke frameworks for their own systems and had the expertise in-house. There was never pressure to make it accessible to outsiders. The academic literature barely covers the technique at all, so the accessibility question has not been posed as a research problem.

**"How do you know this problem is real and not invented?"**

Three independent pieces of evidence. The etcd maintainers state that maintaining correctness guarantees requires unsustainable effort and expertise. FoundationDB spent two years on framework construction before beginning the product. And S2 published a detailed account of discovering their simulations were not deterministic and hunting the causes by hand through trace logs.

**"Which language and system will you target?"**

One language, chosen at the start and not revisited — most likely Python or Go, since both have mature distributed systems in open source and tractable analysis tooling. The target system will be a medium-sized distributed store or consensus implementation, selected for being realistic but comprehensible.

**"What if you find no non-determinism in the target?"**

Extremely unlikely given that nearly every real system contains clock reads and map iteration. But if it happened, that result would itself be interesting and we would switch to a second target; candidate selection is cheap.

**"Does this need a cluster or special infrastructure?"**

No. DST exists specifically to run a whole distributed system inside one process on one machine. A laptop is the intended environment.

## Risks and scope control

**The dominant risk is scope, and it has a specific shape: the temptation to build the framework.**

Once the detection tool works, the obvious next step looks like building the simulation harness itself — the deterministic clock, the simulated network, the fault injector. It is the natural continuation and it would be genuinely satisfying to build. FoundationDB spent two years on exactly that, with a full team.

We must not. The project is the detection and localisation tool. If a harness is needed for validation, we adopt an existing one rather than writing our own.

**Second risk — target selection.** Choose something too large and the analysis never finishes; too small and there is no non-determinism worth finding. We will shortlist three or four candidate systems early, assess each for size and dependency complexity, and commit to one.

**Third risk — positioning for publication.** This is the weakest of the five candidates on venue clarity. DST is an industrial practice with thin academic literature, which is the opportunity but also means there is no obvious workshop that routinely accepts this kind of work. We would need to position it carefully, most likely as a testing and analysis contribution at an ICSE, FSE, or ISSTA workshop, and the framing matters more here than for the other options.

**What makes the risk acceptable:** every part produces a measurable result. Detection count, false positive rate, and reproducibility before versus after are all objective numbers that exist regardless of how the validation turns out.

**The strongest argument for this project:** the pitch is immediately legible to any faculty member. *Kubernetes runs on etcd, etcd had consistency bugs, and the technique that catches those bugs takes two years to adopt — we are building the tool that shortens that.*
