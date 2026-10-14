# PROVENANCE - Research Methodology & Benchmark Protocol

## Benchmark Dataset
- 20 Tasks: 10 state machine workflows, 10 access control services.
- 80 Semantic Mutants + 20 Clean Controls.
- Finite domain bounds up to D <= 5,120.

## Metric Formulations
- Fault Detection Rate (FDR): Caught Mutants / Total Faulty Mutants (N=80).
- False Acceptance Rate (FAR): Missed Mutants / Total Faulty Mutants (N=80).
- False Alarm Rate: False Positives / Total Controls (N=20).
- Confidence Intervals: Calculated via Wilson score interval (95% confidence).
