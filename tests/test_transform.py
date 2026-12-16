import pandas as pd
import pytest

from pipeline import transform


def test_to_frame_renames_and_types_columns(sample_response):
    df = transform.to_frame("Tampa", sample_response)

    assert list(df.columns) == transform.OUTPUT_COLUMNS
    assert len(df) == 5
    assert (df["city"] == "Tampa").all()
    assert pd.api.types.is_datetime64_any_dtype(df["observed_at"])


def test_validate_drops_nulls_and_out_of_range(sample_response):
    df = transform.validate(transform.to_frame("Tampa", sample_response))

    # Row 3 has a null temperature, row 5 has 99 °C: both are removed.
    assert len(df) == 3
    assert df["temperature_c"].max() < 50


def test_validate_removes_duplicate_keys(sample_response):
    frame = transform.to_frame("Tampa", sample_response)
    doubled = pd.concat([frame, frame], ignore_index=True)

    assert len(transform.validate(doubled)) == 3


def test_transform_combines_cities(sample_response):
    df = transform.transform({"Tampa": sample_response, "Miami": sample_response})

    assert set(df["city"]) == {"Tampa", "Miami"}
    assert len(df) == 6


def test_missing_hourly_block_raises():
    with pytest.raises(ValueError):
        transform.to_frame("Tampa", {"latitude": 0})
