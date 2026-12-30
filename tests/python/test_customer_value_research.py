import pandas as pd
import pytest

from commerceiq.research.customer_value import load_online_retail_ii, run_customer_value_study


def make_transactions():
    rows = []
    start = pd.Timestamp("2020-01-01")
    for customer in range(1, 36):
        for month in range(22):
            if (customer + month) % 4 == 0:
                continue
            date = start + pd.DateOffset(months=month, days=customer % 20)
            rows.append({
                "invoice_number": f"{customer}-{month}", "invoice_date": date,
                "customer_id": str(customer), "quantity": 1 + customer % 3,
                "line_revenue": float(10 + customer * 2 + month),
            })
    return pd.DataFrame(rows)


def test_online_retail_loader_excludes_cancelled_and_nonpositive_lines(tmp_path):
    path = tmp_path / "retail.csv"
    pd.DataFrame([
        {"Invoice": "100", "InvoiceDate": "01/01/2011 10:00", "Quantity": 2, "Price": 5, "Customer ID": 7},
        {"Invoice": "C101", "InvoiceDate": "01/02/2011 10:00", "Quantity": 1, "Price": 5, "Customer ID": 7},
        {"Invoice": "102", "InvoiceDate": "01/03/2011 10:00", "Quantity": -1, "Price": 5, "Customer ID": 7},
    ]).to_csv(path, index=False)
    result = load_online_retail_ii(path)
    assert len(result) == 1
    assert result.iloc[0]["line_revenue"] == 10
    assert result.iloc[0]["customer_id"] == "7"


def test_customer_value_study_uses_future_revenue_holdout_and_reports_baselines():
    result = run_customer_value_study(make_transactions(), horizon_months=6, step_months=3)
    assert result["target_is_profit"] is False
    assert result["target_is_net_of_returns"] is False
    assert result["evaluation_customers"] > 10
    assert result["training_examples"] > 10
    assert result["model_metrics"]["mae"] >= 0
    assert result["historical_revenue_baseline_metrics"]["mae"] >= 0
    assert set(result["decile_summary"].columns) >= {
        "predicted_decile", "mean_predicted_future_revenue", "mean_actual_future_revenue"
    }
    assert result["segment_stability_ari"] >= -1


def test_customer_value_rejects_insufficient_temporal_history():
    frame = make_transactions().query("invoice_date < '2020-10-01'")
    with pytest.raises(ValueError):
        run_customer_value_study(frame, horizon_months=6, step_months=3)
