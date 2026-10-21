"""Authored synthetic exercises; execution is local and never scored here."""

EXERCISES = {
    "ml.python.arrays": "Compare a loop with broadcasting on a 2D synthetic array; check shapes, "
    "numeric equality, copies and allocated bytes.",
    "ml.python.reproducibility": "Run a synthetic train/validation experiment twice. Record seeds, "
    "split indices, versions and one remaining source of nondeterminism.",
    "ml.python.pipelines": "Construct a synthetic loading/transform/training pipeline. Test that "
    "batch boundaries do not drop or duplicate samples.",
    "ml.fundamentals.generalization": "Create train/validation learning curves for a small and "
    "large model. Compare model capacity with a deliberately shifted validation sample.",
    "ml.fundamentals.regularization": "Compare unregularized and regularized fits on noisy "
    "synthetic features. Keep the split fixed and report both train and held-out errors.",
    "ml.fundamentals.baselines": "Compare a constant predictor with a simple linear baseline "
    "on a synthetic task. Explain when added complexity is unsupported.",
    "ml.preprocessing.leakage": "Compare scaling before splitting with a train-only fitted "
    "pipeline. Add an extreme held-out value and verify training statistics do not change.",
    "ml.preprocessing.transforms": "Fit scaling and encoding on synthetic training rows. "
    "Test missing values and an unseen held-out category without refitting on test data.",
    "ml.preprocessing.quality": "Create duplicate rows, missing labels and a shifted feature. "
    "Write checks that expose each defect and document what each check cannot establish.",
    "ml.evaluation.metrics": "Build two synthetic confusion matrices with equal accuracy "
    "but different error costs. Compare precision, recall and the decision threshold.",
    "ml.evaluation.imbalance": "Create a 99:1 synthetic classification example. Compare "
    "majority prediction, precision-recall behavior and subgroup confusion matrices.",
    "ml.evaluation.validation": "Compare random and grouped splits on synthetic repeated "
    "entities. Keep a final untouched test set and explain model-selection leakage.",
    "ml.deep-learning.optimization": "Trace one gradient update in a tiny synthetic network. "
    "Compare an excessive learning rate with a stable one and record gradient norms.",
    "ml.deep-learning.architecture": "Compare a linear model and small neural network on a "
    "synthetic nonlinear task. State the input assumptions, parameter counts and validation cost.",
    "ml.deep-learning.attention": "Calculate query-key scores and softmax weights for three "
    "synthetic tokens. Check tensor shapes and the effect of a causal mask.",
    "ml.llm-systems.adaptation": "Calculate trainable parameter counts for a dense update and "
    "rank-r adapters. Design a held-out evaluation that could disprove an improvement claim.",
    "ml.llm-systems.retrieval": "Rank five synthetic documents against two queries. Include "
    "a misleading near match; distinguish retrieval failure from unsupported generation.",
    "ml.llm-systems.generation": "Write a synthetic response contract and cases with invented "
    "facts, missing sources and excess length. Design rejection/fallback checks without API calls.",
    "ml.production.inference": "Time loading and prediction separately on a small local "
    "model. Compare single-item and batched inference without changing validation quality.",
    "ml.production.drift": "Shift one synthetic input distribution while holding labels "
    "fixed, then change label relationships. Separate drift signals from measured quality loss.",
    "ml.production.releases": "Create a model-version manifest and a synthetic canary "
    "evaluation. Specify a rollback threshold and test incompatible preprocessing metadata.",
    "ml.responsible-evaluation.fairness": "Compare false-positive and false-negative rates "
    "for two synthetic subgroups. Explain sample-size and incompatible-fairness limitations.",
    "ml.responsible-evaluation.robustness": "Perturb synthetic inputs within a stated range. "
    "Compare predictions before and after, and describe the untested perturbation space.",
    "ml.responsible-evaluation.privacy": "Draw a synthetic dataset's collection, training and "
    "logging flow. Remove unnecessary identifiers and specify consent and retention boundaries.",
}
