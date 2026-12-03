from decimal import Decimal
import json
import pytest
from tradingagents_lite.retrieval_v8_data_audit import verify_calculation

def sample(op,values,gold,units=None,displays=None,metrics=None):
    units=units or ["USD millions"]*len(values)
    displays=displays or [str(value) for value in values]
    metrics=metrics or ["revenue"]*len(values)
    return {"inputs":[{"value":str(v),"display_value":str(d),"unit":u,"metric":m}
        for v,d,u,m in zip(values,displays,units,metrics)],"formula":{"op":op},"gold_answer":gold}

def test_independent_identity_accepts_explicit_display_units():
    assert verify_calculation(sample("identity",[Decimal("350.018")],"350018 USD millions",displays=["350018"]))

def test_independent_subtraction_preserves_negative_values():
    assert verify_calculation(sample("subtract",[Decimal("10"),Decimal("12")],"-2 USD millions"))
    assert not verify_calculation(sample("subtract",[Decimal("10"),Decimal("12")],"2 USD millions"))

@pytest.mark.parametrize(("op","values","gold"),[
    ("percent_change",["110","100"],"10.00%"),
    ("divide_percent",["25","200"],"12.50%"),
    ("fcf_margin",["50","10","200"],"20.00%"),
    ("multi_page_roa",["10","100"],"10.00%"),
])
def test_independent_decimal_formulas(op,values,gold):
    assert verify_calculation(sample(op,values,gold))

def test_independent_duration_vs_instant_checks_each_input():
    row=sample("duration_vs_instant",["12","80"],json.dumps({"annual_revenue":"12 USD millions","as_of_assets":"80 USD millions"}),metrics=["revenue","assets"],displays=["12","80"])
    assert verify_calculation(row)
    row["gold_answer"]=json.dumps({"annual_revenue":"12 USD millions","as_of_assets":"81 USD millions"})
    assert not verify_calculation(row)

def test_unknown_formula_is_not_implicitly_accepted():
    assert not verify_calculation(sample("future_formula",["1"],"1"))
