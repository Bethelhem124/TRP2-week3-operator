# market

A local simulated market for my own desk: `prospects.py` builds 30 fictional prospects (the 9 people from
my interim world plus 21 more) with behaviours (interested, opt-out, discount, impossible ask, injected
instruction, not now ...), and `sandbox.py` is a mail sandbox that records every send. The local runtime
(`op/runtime.py`) and `evals/run_evals.py` use it. All names and companies are fictional.

The graded market is Sim Hours' own world; its traces are in [../traces](../traces).
