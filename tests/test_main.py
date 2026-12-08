from python_simple_api import main


def test_main_prints_greeting(capsys):
    main()

    assert capsys.readouterr().out == "Hello from python-simple-api!\n"
