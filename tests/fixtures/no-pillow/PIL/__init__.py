"""tests/test_plugin.py puts this in front of the real Pillow when it runs a script of the skill, which has to work
without it."""
raise ImportError("Pillow is out of reach in this test")
