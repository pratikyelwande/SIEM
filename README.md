# SIEM v3 · Network operations, monitoring and incident review

Use [Port review](docs/native.md#review-ports-by-ip) to find an approved asset’s latest imported report. For host controls, see [one-time simulation](docs/lab.md#request-a-simulation) and [MAC plans and observation status](docs/native.md#plan-and-verify-a-mac-change).

Start with the [network operations operator runbook](docs/native.md#network-operations-operator-runbook) and the [network operations report](docs/phase-reports/network-ops.md) on `feat/siem-network-ops-v1` (branched from Phase 12 `b209174`). The [Phase 12 native operator runbook](docs/native.md#phase-12-operator-workflow), [Jarvis verification checklist](docs/network.md#phase-12a--verify-identity-on-jarvis), [local schedule guide](docs/lab.md#phase-12d--maintenance-and-scheduling) and [Phase 12 report](docs/phase-reports/phase-12.md) remain available below. Reports separate live Linux Mint readings from fixture-only and pending verification.

> **Expanded v3 development** — Follow [native setup](docs/native.md), [model training](docs/ml/README.md), [API contracts](docs/architecture/api.yaml), [AI Analyst](docs/analyst.md), [network visibility](docs/network.md), [free advisory feeds and training data](docs/advisories.md), [host health](docs/phase-reports/phase-8.6.md), [isolated lab tests](docs/lab.md), [managed incident triage](docs/learning.md), the [workspace UI](docs/native.md#phase-11-workspace-ui) and the [Phase 11 report](docs/phase-reports/phase-11.md). The instructions below describe the legacy project and should not be used on this branch.

# SIEM
A lightweight SIEM system built with Express.js and React.js. It collects logs, performs port scans, and displays real-time security data on a dashboard. Designed to simplify network monitoring and threat detection, enabling quick responses to vulnerabilities.


### Running the Project

Follow these steps to start the project on your local machine:



#### Frontend Setup

- Navigate to the `frontend` directory and run the following command:

```javascript
npm run dev
```

This will start the development server for the frontend.

#### Backend Setup

Navigate to the `backend` directory and run:

```javascript
npm start
```
This will start the backend server.

Ensure that all dependencies are installed before running the commands. If needed, install them using:

```javascript
npm install
```

in both `frontend` and `backend` directories.

## License

The project's original code is licensed under the [MIT License](LICENSE). Third-party dependencies and datasets remain subject to their own terms. See the [research data card](docs/ml/data-card.md) for dataset attribution and use restrictions.
