"""
SerbisyoDali NLP Evaluation Benchmark Runner
Evaluates intent classification and category routing across the 30 test cases
and computes Accuracy, Precision, Recall, and Macro F1-score.
"""

import json
import os
from collections import defaultdict
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nlp.intent_classifier import classify_intent_and_category
from nlp.attribute_extractor import extract_attributes_and_facts

TEST_CASES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "test_cases.json")


def run_nlp_evaluation():
    if not os.path.exists(TEST_CASES_PATH):
        print(f"Error: Could not find {TEST_CASES_PATH}")
        return

    with open(TEST_CASES_PATH, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    print("=" * 80)
    print(f"SERBISYODALI NLP BENCHMARK EVALUATION (Total Cases: {len(test_cases)})")
    print("=" * 80)

    intent_correct = 0
    category_correct = 0
    total = len(test_cases)

    # For Macro F1 tracking
    classes = set()
    tp = defaultdict(int)
    fp = defaultdict(int)
    fn = defaultdict(int)

    results_table = []

    for tc in test_cases:
        tid = tc["test_id"]
        query = tc["input_query"]
        expected_intent = tc["expected_intent"]
        expected_category = tc["expected_need_category"]

        classes.add(expected_category)

        # Run NLP Pipeline
        nlp_res = classify_intent_and_category(query)
        extracted = extract_attributes_and_facts(query)

        pred_intent = nlp_res["intent"]
        pred_category = nlp_res["category"]

        is_intent_match = (pred_intent == expected_intent)
        is_category_match = (pred_category == expected_category)

        if is_intent_match:
            intent_correct += 1

        if is_category_match:
            category_correct += 1
            tp[expected_category] += 1
        else:
            fp[pred_category] += 1
            fn[expected_category] += 1

        status_str = "PASS" if (is_intent_match and is_category_match) else "FAIL"
        results_table.append({
            "id": tid,
            "type": tc["category_type"],
            "status": status_str,
            "expected_intent": expected_intent,
            "pred_intent": pred_intent,
            "expected_cat": expected_category,
            "pred_cat": pred_category
        })

    # Print Detailed Per-Case Results
    print(f"{'ID':<6} | {'TYPE':<12} | {'STATUS':<6} | {'EXP INTENT':<18} | {'PRED INTENT':<18} | {'EXP CAT':<15} | {'PRED CAT':<15}")
    print("-" * 105)
    for r in results_table:
        print(f"{r['id']:<6} | {r['type']:<12} | {r['status']:<6} | {r['expected_intent']:<18} | {r['pred_intent']:<18} | {r['expected_cat']:<15} | {r['pred_cat']:<15}")

    # Compute Macro F1 for Categories
    f1_list = []
    for c in classes:
        prec = tp[c] / (tp[c] + fp[c]) if (tp[c] + fp[c]) > 0 else 0.0
        rec = tp[c] / (tp[c] + fn[c]) if (tp[c] + fn[c]) > 0 else 0.0
        f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        f1_list.append(f1)

    macro_f1 = sum(f1_list) / len(f1_list) if f1_list else 0.0
    intent_acc = (intent_correct / total) * 100
    category_acc = (category_correct / total) * 100

    print("=" * 80)
    print("SUMMARY METRICS")
    print(f"Total Test Cases Evaluated:       {total}")
    print(f"Intent Classification Accuracy:   {intent_acc:.2f}% ({intent_correct}/{total})")
    print(f"Category Classification Accuracy: {category_acc:.2f}% ({category_correct}/{total})")
    print(f"Category Macro F1-Score:          {macro_f1:.4f}")
    print("=" * 80)


if __name__ == "__main__":
    run_nlp_evaluation()