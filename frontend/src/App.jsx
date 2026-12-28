import { CatalogPage, DocumentsPage } from './Catalog';
import {
    Landmark as CatalogIcon,
    Search as DocumentsIcon,
} from 'lucide-react';
import { Calculator, Wallet } from 'lucide-react';
import Finance from './Finance';
import Answer from './Answer';
import { useEffect, useState } from 'react';

import {
  Landmark,
  MessagesSquare,
  Workflow,
  Plus,
  Send,
  LayoutDashboard,
  ArrowRight,
  ShieldCheck,
  Clock3,
  Database,
  AlertTriangle,
  ChevronRight,
  LoaderCircle,
  FileText,
} from 'lucide-react';

import { getHealth, sendQuestion } from './api';

const PAGES = [
  { id: 'home', label: 'Accueil', icon: LayoutDashboard, description: 'Retrouvez les services disponibles pour votre projet.' },
  { id: 'assistant', label: 'Conseiller immobilier', icon: MessagesSquare, description: 'Posez vos questions sur le financement immobilier.' },
  { id: 'simulation', label: 'Simulation de crédit', icon: Calculator, description: 'Estimez les mensualités et le coût de votre financement.' },
  { id: 'capacity', label: 'Capacité de remboursement', icon: Wallet, description: 'Évaluez votre budget mensuel disponible.' },
  { id: 'catalog', label: 'Catalogue bancaire', icon: CatalogIcon, description: 'Explorez les crédits et les plans d’épargne logement.' },
  { id: 'documents', label: 'Recherche documentaire', icon: DocumentsIcon, description: 'Consultez les passages et les sources du corpus bancaire.' },
  { id: 'observability', label: 'Diagnostic technique', icon: Workflow, description: 'Consultez les traces, les sources et les contrôles du pipeline.' },
];

function Home({ navigate }) {
  return (
    <section className="workspace dashboard">
      <div className="dashboard-hero">
        <div>
          <h1>Préparez votre projet immobilier</h1>
          <p>Estimez votre budget, simulez votre crédit et consultez les conditions documentaires du financement.</p>
          <div className="hero-actions">
            <button className="hero-primary" onClick={() => navigate('simulation')}>
              Simuler un crédit <ArrowRight size={18} />
            </button>
            <button className="hero-secondary" onClick={() => navigate('assistant')}>
              Poser une question
            </button>
          </div>
        </div>

      </div>
      <h2 className="dashboard-section-title">Services de financement</h2>
      <div className="service-grid">
        {PAGES.filter(item => !['home', 'observability'].includes(item.id)).map(item => {
          const Icon = item.icon;
          return (
            <button className="service-card" key={item.id} onClick={() => navigate(item.id)}>
              <span className="service-icon"><Icon size={24} strokeWidth={1.8} /></span>
              <span className="service-content">
                <strong>{item.label}</strong>
                <span>{item.description}</span>
              </span>
              <ChevronRight size={18} className="service-arrow" />
            </button>
          );
        })}
      </div>
      <div className="dashboard-footer">
        <ShieldCheck size={20} />
        <p>CreditAI est un service indépendant de BH Bank. Les simulations sont indicatives et ne constituent pas une offre bancaire.</p>
      </div>
    </section>
  );
}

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
          <span className="tag warning">Simulation non officielle</span>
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
  const [page, setPage] = useState('home');
  const [threadId, setThreadId] = useState(
    () => crypto.randomUUID()
  );

  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [startedAt, setStartedAt] = useState(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState('');

  const results = messages.filter(
    message => message.role === 'assistant'
  );

  const lastResult = results.at(-1)?.result;
  const currentPage = PAGES.find(item => item.id === page) || PAGES[0];

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    if (startedAt === null) return;
    const tick = () => setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
    tick();
    const interval = setInterval(tick, 1000);
    return () => clearInterval(interval);
  }, [startedAt]);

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
    setElapsedSeconds(0);
    setStartedAt(Date.now());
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
      setStartedAt(null);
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
          </div>
        </div>

        <button
          className="new-chat"
          disabled={busy}
          onClick={resetConversation}
        >
          <Plus size={18} /> Nouvelle conversation
        </button>

        <nav className="main-nav" aria-label="Navigation principale">
          {PAGES.filter(item => item.id !== 'observability').map(item => {
            const Icon = item.icon;
            return (
              <button key={item.id} type="button"
                className={page === item.id ? 'nav active' : 'nav'}
                aria-current={page === item.id ? 'page' : undefined}
                onClick={() => setPage(item.id)}>
                <Icon size={19} strokeWidth={1.8} />
                <span>{item.label}</span>
              </button>
            );
          })}
          <div className="nav-divider" />
          <button type="button"
            className={page === 'observability' ? 'nav active' : 'nav'}
            aria-current={page === 'observability' ? 'page' : undefined}
            onClick={() => setPage('observability')}>
            <Workflow size={19} strokeWidth={1.8} />
            <span>Diagnostic technique</span>
          </button>
        </nav>

      </aside>

      <main>
        <header className="topbar">
          <div>
            <p className="breadcrumb">CreditAI <ChevronRight size={13} /> {currentPage.label}</p>
            <h2>{currentPage.label}</h2>
          </div>


        </header>

        {page === 'assistant' && <div className="development-notice" role="note">
          <AlertTriangle size={19} />
          <div>
            Les informations dépendent des documents disponibles.
            Les réponses peuvent être incomplètes et les simulations
            restent indicatives.
          </div>
        </div>}

        {page === 'home' && <Home navigate={setPage} />}

        {page === 'assistant' && (
          <section className="workspace chat-workspace">
            {!messages.length && (
              <div className="welcome">
                <div className="welcome-icon">
                  <MessagesSquare size={28} strokeWidth={1.7} />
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

            <div className="messages" aria-live="polite">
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
                        <Landmark size={19} strokeWidth={1.8} />
                        CreditAI


                      </div>

                      <Answer text={message.result.answer} />

                      <div className="metrics">
                        <span className={'result-status status-' + message.result.status}>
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

                        <div className="answer-source-list">
                          <Sources sources={message.result.sources} />
                        </div>
                      </details>
                    </>
                  )}
                </article>
              ))}

              {busy && (
                <div className="loading" role="status" aria-live="polite">
                  <LoaderCircle className="spinner" size={20} />
                  <span>Traitement de votre demande en cours…</span>
                  <span className="elapsed" aria-live="off">{elapsedSeconds} s</span>
                </div>
              )}

              {error && <div className="error" role="alert">{error}</div>}
            </div>

            <form
              className="composer"
              onSubmit={event => {
                event.preventDefault();
                submit();
              }}
            >
              <textarea
                placeholder="Posez votre question sur le financement immobilier…"
                aria-label="Votre question"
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
            <div className="diagnostic-heading">
              <h1>Dernier traitement</h1>
              <p className="muted">Indicateurs et traces réels de la dernière réponse du conseiller.</p>
            </div>

            <div className="panel">
              <h3>Connexion au serveur</h3>
              <span className={health ? 'connection online' : 'connection'}>
                <span className="dot" />
                {health ? 'Connecté' : 'Indisponible'}
              </span>
            </div>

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
                  <details>
                    <summary>Réponse brute du pipeline</summary>
                    <pre className="raw-answer">{lastResult.answer}</pre>
                  </details>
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
