PYTHON ?= python3
NU ?= $(if $(NU_BIN),$(NU_BIN),nu)

.PHONY: check model-check python-check js-check run

check: model-check python-check js-check

model-check:
	$(NU) --no-config-file model/coercion.nu >/dev/null
	$(NU) --no-config-file model/coercion.nu --mode preserve >/dev/null
	$(NU) --no-config-file model/coercion.nu --mode parse >/dev/null

python-check:
	NU_BIN="$(NU)" $(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) -m py_compile service/server.py

js-check:
	node --check public/app.js

run:
	NU_BIN="$(NU)" $(PYTHON) service/server.py
