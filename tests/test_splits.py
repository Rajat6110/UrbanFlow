import pandas as pd

from ml.features import splits

IDX = pd.date_range("2012-03-01", periods=34272, freq="5min")
STEP = pd.Timedelta("5min")


def test_split_order_and_ratios():
    sp = splits.chronological_split(IDX)
    assert sp.train_end < sp.val_start <= sp.val_end < sp.test_start
    labels = splits.assign(pd.Series(IDX), sp)
    share = labels.value_counts(normalize=True)
    assert abs(share["train"] - 0.7) < 0.001 and abs(share["test"] - 0.2) < 0.001
    assert labels.iloc[0] == "train" and labels.iloc[-1] == "test"


def test_embargo_gap_at_least_horizon():
    sp = splits.chronological_split(IDX, embargo_steps=12)
    assert sp.val_start - sp.train_end >= 13 * STEP
    assert sp.test_start - sp.val_end >= 13 * STEP
    # a train origin's 60-minute target lands before validation starts
    assert sp.train_end + 12 * STEP < sp.val_start


def test_folds_are_expanding_and_disjoint_from_test():
    sp = splits.chronological_split(IDX)
    until = IDX[IDX <= sp.val_end]
    folds = splits.walk_forward_folds(until, n_folds=3, val_days=7, embargo_steps=12)
    assert len(folds) == 3
    ends = [f[0] for f in folds]
    assert ends == sorted(ends) and len(set(ends)) == 3
    for train_end, val_start, val_end in folds:
        assert val_start - train_end >= 13 * STEP
        assert val_end < sp.test_start
        assert val_end - val_start < pd.Timedelta(days=7)
    assert folds[-1][2] == until[-1]
