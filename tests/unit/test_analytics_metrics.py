import pytest

from src.analytics import (
    BusinessMetricsError,
    calculate_customer_metrics,
)

SAMPLE_RECORDS = [
    {"monthly_spend": 100, "churned": 0},
    {"monthly_spend": 200, "churned": 1},
    {"monthly_spend": 300, "churned": 0},
]


def test_calculates_customer_metrics():
    result = calculate_customer_metrics(SAMPLE_RECORDS)

    assert result["customer_count"] == 3
    assert result["churned_customers"] == 1
    assert result["retained_customers"] == 2
    assert result["churn_rate"] == 0.3333
    assert result["retention_rate"] == 0.6667
    assert result["average_customer_spend"] == 200.0


def test_accepts_boolean_churn_indicators():
    records = [
        {"monthly_spend": 100, "churned": False},
        {"monthly_spend": 200, "churned": True},
    ]

    result = calculate_customer_metrics(records)

    assert result["churned_customers"] == 1
    assert result["retained_customers"] == 1


def test_supports_custom_column_names():
    records = [
        {"spend": 100, "is_churned": 1},
        {"spend": 300, "is_churned": 0},
    ]

    result = calculate_customer_metrics(
        records,
        churn_column="is_churned",
        spend_column="spend",
    )

    assert result["customer_count"] == 2
    assert result["churn_rate"] == 0.5
    assert result["average_customer_spend"] == 200.0


def test_supports_metrics_without_spend_column():
    records = [
        {"churned": 1},
        {"churned": 0},
    ]

    result = calculate_customer_metrics(
        records,
        spend_column=None,
    )

    assert result["customer_count"] == 2
    assert result["churn_rate"] == 0.5
    assert "average_customer_spend" not in result


def test_rejects_empty_dataset():
    with pytest.raises(BusinessMetricsError, match="empty"):
        calculate_customer_metrics([])


def test_rejects_invalid_records():
    with pytest.raises(BusinessMetricsError, match="dictionary"):
        calculate_customer_metrics([{"churned": 0}, "invalid"])


def test_rejects_missing_churn_column():
    with pytest.raises(BusinessMetricsError, match="churned"):
        calculate_customer_metrics([{"monthly_spend": 100}])


@pytest.mark.parametrize("value", [2, -1, "yes", None])
def test_rejects_invalid_churn_indicators(value):
    records = [{"monthly_spend": 100, "churned": value}]

    with pytest.raises(BusinessMetricsError, match="churn"):
        calculate_customer_metrics(records)


@pytest.mark.parametrize("value", [-100, float("nan"), float("inf"), True, "100"])
def test_rejects_invalid_spending_values(value):
    records = [{"monthly_spend": value, "churned": 0}]

    with pytest.raises(BusinessMetricsError, match="spending"):
        calculate_customer_metrics(records)


def test_rejects_missing_spend_column():
    records = [{"churned": 0}]

    with pytest.raises(BusinessMetricsError, match="monthly_spend"):
        calculate_customer_metrics(records)


def test_rejects_invalid_column_names():
    with pytest.raises(BusinessMetricsError, match="Churn column"):
        calculate_customer_metrics(SAMPLE_RECORDS, churn_column=" ")

    with pytest.raises(BusinessMetricsError, match="Spend column"):
        calculate_customer_metrics(SAMPLE_RECORDS, spend_column=" ")
