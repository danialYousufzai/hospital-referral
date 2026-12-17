# Hospital Referral Relationship Query Engine

A pure-Python first-order logic (FOL) knowledge representation and backward-chaining
engine, presented through a Streamlit hospital referral directory. It routes service
requests to departments, specialists, operational equipment, and available time
slots. This is an administrative directory demo and does **not** diagnose patients.

## Requirements

- Python 3.9 or newer
- pip

## Run locally

From the `hospital_referral_ui` directory:

```powershell
pip install -r requirements.txt
streamlit run src/app.py
```

## Project structure

```text
hospital_referral_ui/
├── src/
│   ├── fol_core.py       # FOL syntax, unification, backward chaining, proof traces
│   ├── hospital_kb.py    # Hospital facts and referral rules
│   └── app.py            # Streamlit user interface
├── requirements.txt
└── README.md
```

## Demonstration scenarios

- Neuroimaging routes through Radiology because its MRIScanner is operational;
  Neurology's PortableMRI is offline.
- PulmonaryFunctionTest has no valid referral route while its Spirometer is offline.
- StressEchocardiography demonstrates inherited specialist qualification.
- The preset tab includes eleven query cases and a separate twelfth universal
  quantification audit.

## Custom query syntax

Write one atom per line, or join atoms with `&`. Constants are bare names and
variables start with `?`.

```text
RouteReferral(Echocardiography, ?Dept, ?Specialist, ?Slot)
```
