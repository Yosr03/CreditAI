import { useState } from 'react';

import {
  Calculator,
  Wallet,
  TrendingUp,
  Banknote,
  ArrowRight,
  Info,
  LoaderCircle,
  FileText,
} from 'lucide-react';

import { sendFinancialRequest } from './api';
import './finance.css';

const money = value =>
  Number.isFinite(value)
    ? new Intl.NumberFormat('fr-FR', {
        minimumFractionDigits: 3,
        maximumFractionDigits: 3,
      }).format(value)
    : '—';

const percent = value =>
  Number.isFinite(value)
    ? `${(value * 100).toFixed(1)} %`
    : '—';

function Metric({ label, value, unit = 'TND', primary = false }) {
  return (
    <div className={`finance-metric ${primary ? 'primary' : ''}`}>
      <small>{label}</small>
      <strong>{value}</strong>
      {unit && <span>{unit}</span>}
    </div>
  );
}

function FinanceSources({ sources = [] }) {
  return (
    <div className="panel">
      <h3>Sources et méthode de calcul</h3>

      {sources.length === 0 && (
        <p>Aucune source retournée par le backend.</p>
      )}

      {sources.map((source, index) => (
        <div className="finance-source" key={index}>
          <FileText size={18} />

          <div>
            <strong>
              {source.title || source.source_id}
            </strong>

            <small>
              {source.source_id}
              {source.reference && ` · ${source.reference}`}
            </small>

            {source.is_synthetic && (
              <span className="tag warning">
                Simulation non officielle
              </span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

function CreditChart({ data }) {
  const capital = data.amount_tnd;
  const interest = data.total_interest_tnd;
  const total = data.total_repayment_tnd;

  if (
    !Number.isFinite(capital) ||
    !Number.isFinite(interest) ||
    !Number.isFinite(total) ||
    total <= 0
  ) {
    return null;
  }

  const share = Math.min(
    100,
    Math.max(0, capital / total * 100)
  );

  return (
    <div className="panel">
      <h3>Répartition du remboursement</h3>

      <div className="finance-chart">
        <div
          className="finance-donut"
          style={{
            background:
              `conic-gradient(#327d72 0% ${share}%, ` +
              `#d6ad70 ${share}% 100%)`,
          }}
          role="img"
          aria-label={
            `Capital ${share.toFixed(1)} pour cent, ` +
            `intérêts ${(100 - share).toFixed(1)} pour cent`
          }
        >
          <div className="donut-center">
            <strong>{share.toFixed(1)} %</strong>
            <small>Capital</small>
          </div>
        </div>

        <div className="finance-legend">
          <div>
            <span className="legend-square capital" />
            Capital emprunté
            <strong>{money(capital)} TND</strong>
          </div>

          <div>
            <span className="legend-square interest" />
            Intérêts
            <strong>{money(interest)} TND</strong>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Finance({ mode }) {
  const isSimulation = mode === 'simulation';

  const [inputs, setInputs] = useState({
    amount: '80000',
    duration: '180',
    rate: '9',
    income: '2500',
    debt: '200',
    ratio: '40',
  });

  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  function update(name, value) {
    setInputs(previous => ({
      ...previous,
      [name]: value,
    }));

    setResult(null);
    setError('');
  }

  async function calculate(event) {
    event.preventDefault();

    if (busy) return;

    setBusy(true);
    setResult(null);
    setError('');

    const payload = isSimulation
      ? {
          amount_tnd: Number(inputs.amount),
          duration_months: Number(inputs.duration),
          annual_nominal_rate_pct: Number(inputs.rate),
        }
      : {
          monthly_income_tnd: Number(inputs.income),
          existing_monthly_debt_tnd: Number(inputs.debt),
          max_debt_ratio: Number(inputs.ratio) / 100,
        };

    try {
      const response = await sendFinancialRequest(
        isSimulation ? 'simulation' : 'capacity',
        payload
      );

      setResult(response);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function inputField(name, label, min, step, max) {
    return (
      <label className="finance-field">
        <span>{label}</span>

        <input
          type="number"
          value={inputs[name]}
          onChange={event => update(name, event.target.value)}
          min={min}
          max={max}
          step={step}
          required
        />
      </label>
    );
  }

  const data = result?.data;

  return (
    <section className="workspace finance-workspace">
      <div className="finance-heading">
        <div className="welcome-icon">
          {isSimulation
            ? <Calculator size={27} />
            : <Wallet size={27} />}
        </div>

        <div>
          <h1>
            {isSimulation
              ? 'Simulateur de crédit immobilier'
              : 'Capacité de remboursement'}
          </h1>

          <p>
            {isSimulation
              ? 'Estimez vos mensualités et le coût de votre financement.'
              : 'Estimez votre capacité mensuelle selon vos hypothèses.'}
          </p>
        </div>
      </div>

      <div className="finance-note">
        <Info size={20} />

        <span>
          Les paramètres sont des hypothèses de simulation.
          Le résultat ne constitue ni une offre bancaire
          ni une décision d’octroi de crédit.
        </span>
      </div>

      <div className="finance-layout">
        <form className="panel finance-form" onSubmit={calculate}>
          <h3>Paramètres de calcul</h3>

          <fieldset disabled={busy}>
            {isSimulation ? (
              <>
                {inputField('amount', 'Montant du crédit (TND)', 1, 0.001)}

                {inputField('duration', 'Durée (mois)', 1, 1)}

                <label className="finance-field">
                  <span>Durée indicative</span>

                  <input
                    type="range"
                    min="12"
                    max={Math.max(360, Number(inputs.duration) || 12)}
                    step="1"
                    value={inputs.duration}
                    onChange={event =>
                      update('duration', event.target.value)
                    }
                  />

                  <small>
                    {(Number(inputs.duration) / 12).toFixed(1)} ans
                  </small>
                </label>

                {inputField('rate', 'Taux annuel supposé (%)', 0, 0.01)}
              </>
            ) : (
              <>
                {inputField('income', 'Revenu mensuel (TND)', 1, 0.001)}

                {inputField('debt', 'Dettes mensuelles (TND)', 0, 0.001)}

                {inputField('ratio', 'Ratio maximal supposé (%)', 0.01, 0.01, 100)}
              </>
            )}

            <button className="finance-submit" type="submit">
              {busy ? (
                <LoaderCircle className="spinner" size={20} />
              ) : (
                <ArrowRight size={20} />
              )}

              {busy ? 'Calcul en cours…' : 'Effectuer le calcul'}
            </button>
          </fieldset>

          {error && <div className="error">{error}</div>}
        </form>

        <div>
          {!data ? (
            <div className="panel finance-empty">
              {isSimulation
                ? <Banknote size={42} />
                : <TrendingUp size={42} />}

              <h3>Vos résultats apparaîtront ici</h3>

              <p>Renseignez les paramètres et lancez le calcul.</p>
            </div>
          ) : (
            <>
              <div className="finance-results">
                {isSimulation ? (
                  <>
                    <Metric
                      label="Mensualité estimée"
                      value={money(data.monthly_payment_tnd)}
                      primary
                    />

                    <Metric
                      label="Intérêts totaux"
                      value={money(data.total_interest_tnd)}
                    />

                    <Metric
                      label="Remboursement total"
                      value={money(data.total_repayment_tnd)}
                    />
                  </>
                ) : (
                  <>
                    <Metric
                      label="Capacité mensuelle disponible"
                      value={money(data.max_monthly_payment_tnd)}
                      primary
                    />

                    <Metric
                      label="Ratio d’endettement actuel"
                      value={percent(data.current_debt_ratio)}
                      unit=""
                    />

                    <Metric
                      label="Plafond mensuel total"
                      value={money(data.max_total_monthly_debt_tnd)}
                    />
                  </>
                )}
              </div>

              {isSimulation ? (
                <>
                  <CreditChart data={data} />

                  <div className="finance-note">
                    <Info size={18} />
                    Frais et assurances non inclus dans ce calcul.
                  </div>
                </>
              ) : (
                <div className="panel">
                  <h3>Capacité disponible</h3>

                  <p>
                    {data.has_available_capacity
                      ? 'Une capacité mensuelle reste disponible selon les hypothèses saisies.'
                      : 'Aucune capacité supplémentaire selon les hypothèses saisies.'}
                  </p>
                </div>
              )}

              <FinanceSources sources={result.sources} />
            </>
          )}
        </div>
      </div>
    </section>
  );
}
