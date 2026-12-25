import { CatalogPage, DocumentsPage } from './Catalog';
import {
    Landmark as CatalogIcon,
    Search as DocumentsIcon,
} from 'lucide-react';
import { Calculator, Wallet } from 'lucide-react';
import Finance from './Finance';
import { useEffect, useState } from 'react';

import {
  Landmark,
  MessagesSquare,
  Workflow,
  Plus,
  Send,
  Sparkles,
  ShieldCheck,
  Clock3,
  Database,
  AlertTriangle,
  ChevronRight,
  LoaderCircle,
  FileText,
} from 'lucide-react';

import { getHealth, sendQuestion } from './api';

const STATUS_LABELS = {
  answered: 'Réponse fournie',
  abstained: 'Abstention',
  needs_clarification: 'Clarification nécessaire',
  refused: 'Demande refusée',
  error: 'Erreur technique',
};

const SUGGESTIONS = [
  'Que peux-tu faire ?',
  'Quelles sont les conditions du Crédit Direct ?',
  'Quels sont les plans d’épargne logement ?',
  'Simule 80 000 TND sur 180 mois au taux supposé de 9 %.',
];

function formatLatency(ms) {
  if (!Number.isFinite(ms)) return '—';
  return `${(ms / 1000).toFixed(2)} s`;
}

function Sources({ sources = [] }) {
  if (!sources.length) {
    return <p className="muted">Aucune source retournée.</p>;
  }

  return sources.map((source, index) => (
    <div className="source" key={index}>
      <FileText size={17} />
      <div>
        <strong>
          {source.title || source.source_id || 'Source'}
        </strong>

        <small>
          {source.source_id}
          {source.reference ? ` · ${source.reference}` : ''}
        </small>

        {source.is_synthetic && (
          <span className="tag warning">Synthétique</span>
        )}

        {typeof source.url === 'string' &&
          /^https:\/\//i.test(source.url) && (
            <a
              href={source.url}
              target="_blank"
              rel="noreferrer"
            >
              Consulter le document
            </a>
          )}
      </div>
    </div>
  ));
}

function App() {
  const [page, setPage] = useState('assistant');
  const [threadId, setThreadId] = useState(
    () => crypto.randomUUID()
  );

  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState('');

  const results = messages.filter(
    message => message.role === 'assistant'
  );

  const lastResult = results.at(-1)?.result;

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  function resetConversation() {
    if (busy) return;

    setThreadId(crypto.randomUUID());
    setMessages([]);
    setQuestion('');
    setError('');
    setPage('assistant');
  }

  async function submit(text = question) {
    const clean = text.trim();

    if (!clean || busy) return;

    setQuestion('');
    setError('');
    setBusy(true);
    setPage('assistant');

    setMessages(previous => [
      ...previous,
      {
        id: crypto.randomUUID(),
        role: 'user',
        text: clean,
      },
    ]);

    try {
      const result = await sendQuestion(clean, threadId);

      setMessages(previous => [
        ...previous,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          result,
        },
      ]);
    } catch (err) {
      setError(
        err.name === 'AbortError'
          ? 'Le délai de traitement a été dépassé.'
          : err.message
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Landmark size={25} />
          </div>

          <div>
            <strong>CreditAI</strong>
            <small>Assistant immobilier</small>
          </div>
        </div>

        <button
          className="new-chat"
          disabled={busy}
          onClick={resetConversation}
        >
          <Plus size={18} /> Nouvelle conversation
        </button>

        <nav>
          <button
            className={page === 'assistant' ? 'nav active' : 'nav'}
            onClick={() => setPage('assistant')}
          >
            <MessagesSquare size={19} />
            Assistant IA
          </button>

          <button
            className={page === 'observability' ? 'nav active' : 'nav'}
            onClick={() => setPage('observability')}
          >
            <Workflow size={19} />
            Observabilité NLP
          </button>
          <button
            className={page === 'simulation' ? 'nav active' : 'nav'}
            onClick={() => setPage('simulation')}
          >
            <Calculator size={19} />
            Simulateur de crédit
          </button>

          <button
            className={page === 'capacity' ? 'nav active' : 'nav'}
            onClick={() => setPage('capacity')}
          >
            <Wallet size={19} />
            Capacité de remboursement
          </button>
        <button
            type="button"
            className={`bank-nav-button ${page === 'catalog' ? 'active' : ''}`}
            onClick={() => setPage('catalog')}
          >
            <CatalogIcon size={20} />
            Catalogue bancaire
          </button>

          <button
            type="button"
            className={`bank-nav-button ${page === 'documents' ? 'active' : ''}`}
            onClick={() => setPage('documents')}
          >
            <DocumentsIcon size={20} />
            Recherche documentaire
          </button>

        </nav>

        <div className="sidebar-bottom">
          <span className={health ? 'connection online' : 'connection'}>
            <span className="dot" />
            {health ? 'Backend connecté' : 'Backend indisponible'}
          </span>

          <small>Prototype académique · BH Bank</small>
        </div>
      </aside>

      <main>
        <header>
          <div>
            <h2>
              {page === 'assistant'
                ? 'Assistant immobilier'
                : page === 'simulation'
                  ? 'Simulateur de crédit'
                  : page === 'capacity'
                    ? 'Capacité de remboursement'
                    : page === 'catalog' ? 'Catalogue bancaire' : page === 'documents' ? 'Recherche documentaire' : 'Observabilité NLP'}
            </h2>

            <p>Recherche documentaire et simulations financières</p>
          </div>

          <span className="tag">
            <ShieldCheck size={15} />
            Prototype académique
          </span>
        </header>

        <div className="development-notice">
          <AlertTriangle size={19} />
          <div>
            Le chat utilise un pipeline avec Guardrails et NeMo.
            Ces contrôles ne garantissent pas l’exactitude de toutes
            les réponses. Les simulations restent indicatives.
          </div>
        </div>

        {page === 'assistant' && (
          <section className="workspace">
            {!messages.length && (
              <div className="welcome">
                <div className="welcome-icon">
                  <Sparkles size={30} />
                </div>

                <h1>Parlons de votre projet immobilier.</h1>

                <p>
                  Explorez les documents bancaires et
                  les capacités de simulation de CreditAI.
                </p>

                <div className="suggestions">
                  {SUGGESTIONS.map(item => (
                    <button
                      key={item}
                      disabled={busy}
                      onClick={() => submit(item)}
                    >
                      {item}
                      <ChevronRight size={17} />
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="messages">
              {messages.map(message => (
                <article
                  key={message.id}
                  className={`message ${message.role}`}
                >
                  {message.role === 'user' ? (
                    message.text
                  ) : (
                    <>
                      <div className="message-title">
                        <Sparkles size={18} />
                        CreditAI


                      </div>

                      <details>
                        <summary>Afficher la réponse de l’agent</summary>

                        <p className="answer">
                          {message.result.answer}
                        </p>
                      </details>

                      <div className="metrics">
                        <span>
                          {STATUS_LABELS[message.result.status]
                            || message.result.status}
                        </span>

                        <span>
                          <Clock3 size={14} />
                          {formatLatency(message.result.latency_ms)}
                        </span>
                      </div>

                      <details>
                        <summary>
                          Sources ({message.result.sources?.length || 0})
                        </summary>

                        <Sources sources={message.result.sources} />
                      </details>
                    </>
                  )}
                </article>
              ))}

              {busy && (
                <div className="loading">
                  <LoaderCircle className="spinner" size={20} />
                  Agent en cours de traitement…
                </div>
              )}

              {error && <div className="error">{error}</div>}
            </div>

            <form
              className="composer"
              onSubmit={event => {
                event.preventDefault();
                submit();
              }}
            >
              <textarea
                placeholder="Posez votre question..."
                value={question}
                maxLength={4000}
                disabled={busy}
                rows={2}
                onChange={event => setQuestion(event.target.value)}
              />

              <button
                type="submit"
                disabled={busy || !question.trim()}
                aria-label="Envoyer"
              >
                <Send size={20} />
              </button>
            </form>
          </section>
        )}

        {(page === 'simulation' || page === 'capacity') && (
          <Finance key={page} mode={page} />
        )}
        {page === 'catalog' && <CatalogPage />}

        {page === 'documents' && <DocumentsPage />}

        {page === 'observability' && (
          <section className="workspace">
            <h1>Dernière exécution agentique</h1>

            {!lastResult ? (
              <div className="panel">
                Lancez une question pour observer les
                résultats réels de l’agent.
              </div>
            ) : (
              <>
                <div className="stat-grid">
                  <div className="panel">
                    <Clock3 />
                    <small>Latence</small>
                    <strong>
                      {formatLatency(lastResult.latency_ms)}
                    </strong>
                  </div>

                  <div className="panel">
                    <Workflow />
                    <small>Appels LLM</small>
                    <strong>{lastResult.llm_calls}</strong>
                  </div>

                  <div className="panel">
                    <Database />
                    <small>Appels d’outils</small>
                    <strong>
                      {lastResult.tool_calls?.length || 0}
                    </strong>
                  </div>

                  <div className="panel">
                    <FileText />
                    <small>Sources</small>
                    <strong>
                      {lastResult.sources?.length || 0}
                    </strong>
                  </div>
                </div>

                <div className="panel">
                  <h3>Statut retourné</h3>
                  <code>{lastResult.status}</code>

                  <h3>Mode backend</h3>
                  <code>{lastResult.backend_mode}</code>

                  <h3>Pipeline Guardrails</h3>
                  <p>
                    {lastResult.guardrails_active
                      ? 'Actif'
                      : 'Non actif'}
                  </p>

                  <h3>Résultat des contrôles</h3>
                  <p>
                    {lastResult.guardrails?.passed === true
                      ? 'Contrôles réussis'
                      : lastResult.guardrails?.passed === false
                        ? 'Contrôles non validés'
                        : 'Non disponible'}
                  </p>

                  <h3>NeMo Input Rails</h3>
                  <code>
                    {lastResult.guardrails?.nemo?.input
                      ?? 'Non disponible'}
                  </code>

                  <h3>NeMo Output Rails</h3>
                  <code>
                    {lastResult.guardrails?.nemo?.output
                      ?? 'Non disponible'}
                  </code>

                  {!!lastResult.guardrails?.violations?.length && (
                    <>
                      <h3>Motifs de validation</h3>
                      <ul>
                        {lastResult.guardrails.violations.map(
                          (reason, index) => (
                            <li key={index}>{reason}</li>
                          )
                        )}
                      </ul>
                    </>
                  )}
                </div>

                <div className="panel">
                  <h3>Sources documentaires</h3>
                  <Sources sources={lastResult.sources} />
                </div>

                <div className="panel">
                  <h3>Traces des outils</h3>

                  {!lastResult.tool_calls?.length && (
                    <p>Aucun outil exécuté.</p>
                  )}

                  {lastResult.tool_calls?.map((call, index) => (
                    <details key={index}>
                      <summary>{call.tool_name}</summary>
                      <pre>{JSON.stringify(call, null, 2)}</pre>
                    </details>
                  ))}
                </div>
              </>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
