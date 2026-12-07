"""Pruebas propias del estudiante.

Sustituyen los tres casos omitidos por pruebas reales de reglas financieras,
seguridad/permisos e idempotencia. Cada caso comprueba condiciones adicionales
a las pruebas visibles y reutiliza las fixtures de conftest.
"""

from __future__ import annotations

import json

from app.store import store

from .conftest import graphql


SERIES_QUERY = """
query Series($accountId: ID!, $fromDate: Date!, $toDate: Date!) {
  accountFinancialSeries(
    accountId: $accountId
    fromDate: $fromDate
    toDate: $toDate
  ) {
    openingBalance
    closingBalance
    points {
      date
      totalIncome
      totalExpense
      net
      balance
    }
  }
}
"""

CREATE_TRANSACTION = """
mutation Create($input: CreateTransactionInput!) {
  createTransaction(input: $input) {
    id
    amount
    idempotencyKey
  }
}
"""


def test_student_financial_invariant(client) -> None:
    """Un ingreso nuevo en un período de un día mueve el saldo y los totales."""
    created = graphql(
        client,
        "admin-empresa-a",
        CREATE_TRANSACTION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-01",
                "transactionType": "INCOME",
                "amount": "50.00",
                "idempotencyKey": "student-financial-key",
            }
        },
    )
    assert "errors" not in created
    assert created["data"]["createTransaction"]["amount"] == "50.00"

    response = graphql(
        client,
        "admin-empresa-a",
        SERIES_QUERY,
        {
            "accountId": "account-a-bank",
            "fromDate": "2026-11-01",
            "toDate": "2026-11-01",
        },
    )
    assert "errors" not in response
    series = response["data"]["accountFinancialSeries"]

    # Banco: saldo base 1000.00 + tx-prior activa del 2026-10-31 (200.00).
    assert series["openingBalance"] == "1200.00"
    assert len(series["points"]) == 1
    point = series["points"][0]
    assert point["date"] == "2026-11-01"
    # 300.00 de la semilla del 2026-11-01 + 50.00 recién creado.
    assert point["totalIncome"] == "350.00"
    assert point["totalExpense"] == "0.00"
    assert point["net"] == "350.00"
    assert point["balance"] == "1550.00"
    assert series["closingBalance"] == "1550.00"
    # La representación conserva dos decimales (no se convierte a float).
    assert point["totalIncome"].split(".")[1] == "00"
    assert series["openingBalance"].split(".")[1] == "00"


def test_student_security_case(client) -> None:
    """Distingue autenticación, permiso insuficiente y aislamiento por empresa."""
    own_variables = {
        "accountId": "account-a-bank",
        "fromDate": "2026-11-01",
        "toDate": "2026-11-07",
    }

    unauthorized = graphql(client, "token-inexistente", SERIES_QUERY, own_variables)
    assert unauthorized["data"] is None
    assert unauthorized["errors"][0]["message"] == "No autorizado"

    forbidden = graphql(
        client,
        "consulta-empresa-a",
        CREATE_TRANSACTION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-01",
                "transactionType": "INCOME",
                "amount": "10.00",
                "idempotencyKey": "student-security-key",
            }
        },
    )
    assert forbidden["data"] is None
    assert forbidden["errors"][0]["message"] == "Permiso insuficiente"

    foreign = graphql(
        client,
        "admin-empresa-a",
        SERIES_QUERY,
        {**own_variables, "accountId": "account-b-private"},
    )
    assert foreign["data"] is None
    assert foreign["errors"][0]["message"] == "Cuenta no disponible"
    raw = json.dumps(foreign, ensure_ascii=False)
    assert "Cuenta privada" not in raw
    assert "7500.00" not in raw
    assert "company-b" not in raw


def test_student_idempotency_case(client) -> None:
    """Un reintento idéntico reutiliza el movimiento; datos distintos se rechazan."""
    variables = {
        "input": {
            "accountId": "account-a-bank",
            "transactionDate": "2026-11-07",
            "transactionType": "INCOME",
            "amount": "25.00",
            "idempotencyKey": "student-idempotency-key",
        }
    }

    first = graphql(client, "admin-empresa-a", CREATE_TRANSACTION, variables)
    second = graphql(client, "admin-empresa-a", CREATE_TRANSACTION, variables)
    assert "errors" not in first
    assert "errors" not in second
    first_id = first["data"]["createTransaction"]["id"]
    assert second["data"]["createTransaction"]["id"] == first_id
    assert (
        sum(
            transaction.idempotency_key == "student-idempotency-key"
            for transaction in store.transactions
        )
        == 1
    )

    different = graphql(
        client,
        "admin-empresa-a",
        CREATE_TRANSACTION,
        {"input": {**variables["input"], "amount": "30.00"}},
    )
    assert different["data"] is None
    assert "otros datos" in different["errors"][0]["message"].lower()
    assert (
        sum(
            transaction.idempotency_key == "student-idempotency-key"
            for transaction in store.transactions
        )
        == 1
    )
