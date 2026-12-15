# Contributing

Fork the repository and use a topic branch. Keep host SDK imports inside adapters. Add a failing fixture for geometry changes, and include both successful and rejected requests for protocol changes. Keep the JSON Schema and examples in sync.

```sh
python -m pip install -e ".[dev,mcp,code]"
python -m unittest -v
python examples/code_demo.py
python -m mypy
ruff check layout_tool examples test_agent.py test_motion.py explodeLayout.py
ruff format --check layout_tool examples test_agent.py test_motion.py explodeLayout.py
```

For the optional CAD tests use Python 3.12 with `python -m pip install ".[cad,dev]"`. See [CAD experiments](docs/cad.md) for the sample assemblies.

Run the following in separate temporary Blender processes. The first script clears the factory scene.

```sh
blender -b --factory-startup --python-exit-code 1 -P headless.py
blender -b --factory-startup --python-exit-code 1 -P examples/blender_lamp.py -- --test-slide
```

For Maya standalone use `mayapy headless.py`. The mocked tests cannot validate the interactive UI. Report your host and Python versions with any failures.
