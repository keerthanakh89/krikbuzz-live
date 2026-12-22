from app.predictions import bucket_for, points_for
from app.security import hash_password, verify_password
from app.simulator import RUN_CHOICES, SimState, next_ball


def test_bucket_boundaries():
    assert bucket_for(0) == "0-5"
    assert bucket_for(5) == "0-5"
    assert bucket_for(6) == "6-10"
    assert bucket_for(10) == "6-10"
    assert bucket_for(11) == "11+"
    assert bucket_for(25) == "11+"


def test_points_exact_and_adjacent():
    assert points_for("6-10", "6-10") == 10
    assert points_for("6-10", "0-5") == 3
    assert points_for("6-10", "11+") == 3


def test_points_far_bucket_is_zero():
    assert points_for("0-5", "11+") == 0
    assert points_for("11+", "0-5") == 0


def test_password_hash_roundtrip():
    h = hash_password("correct-horse")
    assert h != "correct-horse"
    assert verify_password("correct-horse", h)
    assert not verify_password("wrong-password", h)


def test_simulator_legal_balls_and_overs():
    state = SimState(last_seq=0)
    last_over = 0
    legal_in_over = 0
    for _ in range(300):
        ball = next_ball(state)
        assert ball["seq"] == state.seq
        assert ball["runs"] in RUN_CHOICES or ball["runs"] == 1
        if ball["over"] != last_over:
            assert legal_in_over == 6 or legal_in_over == 0
            last_over = ball["over"]
            legal_in_over = 0
        if ball["is_legal"]:
            assert ball["ball_in_over"] == legal_in_over
            legal_in_over += 1