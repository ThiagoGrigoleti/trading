from market_copilot.replay import player


def test_no_public_replay_path_bypasses_gate() -> None:
    assert not hasattr(player, "iter_replay_decisions")
