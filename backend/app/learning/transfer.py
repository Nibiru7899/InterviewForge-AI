"""Authored AI/ML transfer cases; separate from the local study exercises."""

VERSION = "transfer.v1"
CASES = {
    "ml.python.arrays": "A sensor batch has shape (8, 1, 3), while calibration has shape (8, 3). "
    "The subtraction unexpectedly returns more values than the sensor batch.",
    "ml.python.reproducibility": "A serialized experiment reproduces on one CPU machine but "
    "not after changing data-loader worker count; the random seed is unchanged.",
    "ml.python.pipelines": "A streaming loader resumes after a crash at batch 17; some samples "
    "appear twice and others disappear from the epoch.",
    "ml.fundamentals.generalization": "A classifier works on hospital A and deteriorates on "
    "hospital B although both hospitals show similar training label proportions.",
    "ml.fundamentals.regularization": "Increasing a weight penalty improves one validation "
    "split but makes another independently collected split worse.",
    "ml.fundamentals.baselines": "A forecasting model beats last week's observed value but "
    "does not beat a seasonal naive forecast.",
    "ml.preprocessing.leakage": "Patients have several visits. Random row splitting gives "
    "excellent results; holding out entire patients produces a sharp performance drop.",
    "ml.preprocessing.transforms": "A production encoder receives a category absent from "
    "training, and the prediction matrix has a different column count.",
    "ml.preprocessing.quality": "A labeling vendor changes guidelines halfway through a "
    "dataset delivery, while missingness and duplicate rates remain stable.",
    "ml.evaluation.metrics": "A screening system must send no more than 100 daily cases for "
    "manual review; two thresholds have the same F1 but different review volumes.",
    "ml.evaluation.imbalance": "The positive class becomes ten times rarer after launch, "
    "while sensitivity and specificity on a fixed test set remain unchanged.",
    "ml.evaluation.validation": "A time-series model is selected using repeated checks of "
    "next month's outcomes; the nominal test set never enters gradient training.",
    "ml.deep-learning.optimization": "Training loss suddenly becomes non-finite after a "
    "mixed-precision configuration change, although the data and architecture are unchanged.",
    "ml.deep-learning.architecture": "An image classifier is transferred to irregularly "
    "sampled sensor events, with a strict memory ceiling and very few labeled examples.",
    "ml.deep-learning.attention": "A decoder's output for the first token changes when an "
    "unseen future token is appended, despite a claimed causal attention mask.",
    "ml.llm-systems.adaptation": "An adapter is merged into a quantized deployment model; "
    "its held-out outputs differ from the unmerged adapter configuration.",
    "ml.llm-systems.retrieval": "A document index contains current and revoked policy pages; "
    "the top-ranked chunk is highly similar but no longer authoritative.",
    "ml.llm-systems.generation": "A generator obeys a JSON schema yet invents a citation that "
    "cannot be found in its supplied context.",
    "ml.production.inference": "Throughput improves with larger batches while the 99th "
    "percentile waiting time exceeds the service deadline.",
    "ml.production.drift": "An input-distribution alarm fires during a holiday, but labels "
    "arrive only after two weeks and current prediction quality is unknown.",
    "ml.production.releases": "A canary model passes offline validation but its feature "
    "schema is incompatible with an older serving replica during rollback.",
    "ml.responsible-evaluation.fairness": "Two subgroups have equal overall accuracy but "
    "different false-negative rates, with only twelve positive examples in one subgroup.",
    "ml.responsible-evaluation.robustness": "A model is stable to Gaussian noise yet fails "
    "under a small structured input shift that was absent from the perturbation test.",
    "ml.responsible-evaluation.privacy": "A model endpoint returns a rare training sentence "
    "verbatim even after direct identifiers were removed from its training inputs.",
}


SECOND_CASES = {
    "ml.python.arrays": "A sliced image array shares storage with its parent. Normalizing "
    "the slice unexpectedly changes a later evaluation input.",
    "ml.python.reproducibility": "Two identical saved checkpoints give different evaluation "
    "predictions because one process leaves the network in training mode.",
    "ml.python.pipelines": "A preprocessing cache is reused after the feature schema changes; "
    "training completes but predicts with misordered columns.",
    "ml.fundamentals.generalization": "A model's training error and held-out error both remain "
    "high when additional same-distribution training rows are collected.",
    "ml.fundamentals.regularization": "A sparse linear model loses a useful weak feature when "
    "the penalty is strengthened, even though its coefficient norm decreases.",
    "ml.fundamentals.baselines": "A classification dataset contains a cheap rule-based signal; "
    "a neural model's headline score is lower than a transparent rules baseline.",
    "ml.preprocessing.leakage": "A fraud feature includes chargeback status recorded after "
    "the transaction decision. Offline test accuracy is excellent.",
    "ml.preprocessing.transforms": "A scaler trained on one measurement unit receives "
    "deployment values in another unit; all values remain inside the allowed numeric range.",
    "ml.preprocessing.quality": "Two data exports use different identifiers for the same "
    "entity, so an exact-row duplicate check misses repeated examples.",
    "ml.evaluation.metrics": "A search ranker is judged by classification accuracy although "
    "users only inspect the first five retrieved results.",
    "ml.evaluation.imbalance": "A rare-event model reports a high ROC-AUC but most positive "
    "alerts are false alarms at the chosen operating threshold.",
    "ml.evaluation.validation": "A tuning pipeline repeatedly chooses a configuration using "
    "the same held-out fold; its final advertised accuracy comes from that fold too.",
    "ml.deep-learning.optimization": "Gradient norms vanish in early layers while output-layer "
    "gradients remain large; simply increasing the learning rate makes loss unstable.",
    "ml.deep-learning.architecture": "A long-sequence model exceeds device memory because "
    "its intermediate activations grow with input length, despite a modest parameter count.",
    "ml.deep-learning.attention": "Padding tokens receive substantial attention weight "
    "although they contain no task information and should have been masked.",
    "ml.llm-systems.adaptation": "Training loss falls while every base-model parameter is "
    "frozen; an engineer claims this proves the adapter improved held-out task quality.",
    "ml.llm-systems.retrieval": "A query retrieves a paraphrase with similar vocabulary but "
    "misses the paragraph containing an exact exception to the requested policy.",
    "ml.llm-systems.generation": "Changing decoding temperature reduces response variation, "
    "but unsupported factual assertions persist in repeated outputs.",
    "ml.production.inference": "A model's isolated prediction time is fast, but cold-start "
    "weight loading makes the first service request miss its deadline.",
    "ml.production.drift": "Prediction quality degrades although monitored input marginals "
    "remain stable; the relationship between features and labels may have changed.",
    "ml.production.releases": "A model registry restores an older checkpoint while serving "
    "continues using the new tokenizer and an incompatible label mapping.",
    "ml.responsible-evaluation.fairness": "A single global threshold reduces total errors "
    "but raises false-positive rates for a protected subgroup.",
    "ml.responsible-evaluation.robustness": "A text classifier tolerates typos but changes "
    "predictions after a meaning-preserving change in sentence structure.",
    "ml.responsible-evaluation.privacy": "A training log exposes a rare sensitive attribute "
    "even though the served model never returns the original training records.",
}


def prompts(topic_id: str, method: str, scenario: str = "normal_operation") -> str | None:
    case = (CASES if scenario == "normal_operation" else SECOND_CASES).get(topic_id)
    # These two repaired objectives now validate scenario conditions separately.
    # Preserve the published catalog; render explicit fresh transfer conditions.
    if scenario != "normal_operation":
        repaired_cases = {
            "ml.fundamentals.baselines": {
                "edge_case": (
                    "A training dataset has only one class; a constant classifier is "
                    "compared with a neural model on held-out predictions."
                ),
                "changed_constraints": (
                    "Class proportions change after launch; a majority-class predictor "
                    "is compared with a neural classifier on held-out predictions."
                ),
            },
            "ml.evaluation.metrics": {
                "edge_case": (
                    "A classifier predicts no positives; precision has a zero denominator "
                    "although accuracy looks high."
                ),
                "changed_constraints": (
                    "The review budget drops after launch; two classifier thresholds "
                    "have the same F1 but different false-positive costs."
                ),
            },
        }
        if topic_id in repaired_cases:
            case = repaired_cases[topic_id][scenario]
    if not case:
        return None
    question = {
        "mechanism": "What mechanism could explain this behavior? Use the concrete inputs "
        "and distinguish what is known from what still needs checking.",
        "decision": "Which two approaches would you compare, and what constraint would "
        "decide between them?",
        "diagnosis": "What evidence would distinguish two plausible causes of this failure?",
        "validation": "What test would verify a proposed fix, and which failure could that "
        "test still miss?",
    }[method]
    return case + " " + question
