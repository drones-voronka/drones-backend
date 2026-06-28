from main import sample_for


# Ротация по индексу
def test_sample_rotation() -> None:
    samples = [f"/samples/{i:02d}.mp4" for i in range(1, 11)]
    assert sample_for(0, samples) == "/samples/01.mp4"
    assert sample_for(9, samples) == "/samples/10.mp4"
    assert sample_for(10, samples) == "/samples/01.mp4"
    assert sample_for(11, samples) == "/samples/02.mp4"


# Пустой список безопасен
def test_sample_empty() -> None:
    assert sample_for(0, []) == ""
