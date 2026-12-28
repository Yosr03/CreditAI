import React, { useEffect, useMemo, useState } from 'react';
import {
    Landmark,
    Search,
    FileText,
    ExternalLink,
    AlertTriangle,
    LoaderCircle,
    Info,
} from 'lucide-react';

import { getCatalog, searchDocuments } from './api';
import './catalog.css';

const numberFormat = new Intl.NumberFormat('fr-TN', {
    maximumFractionDigits: 3,
});

function money(value) {
    if (value === null || value === undefined || value === '') {
        return '—';
    }

    const parsed = Number(value);

    return Number.isFinite(parsed)
        ? `${numberFormat.format(parsed)} TND`
        : '—';
}

function percent(value) {
    if (value === null || value === undefined || value === '') {
        return '—';
    }

    const parsed = Number(value);

    return Number.isFinite(parsed)
        ? `${numberFormat.format(parsed)} %`
        : '—';
}

function synthetic(value) {
    return value === true ||
        String(value).toLowerCase() === 'true';
}

function safeUrl(value) {
    try {
        const url = new URL(value);

        return url.protocol === 'https:'
            ? url.href
            : null;
    } catch {
        return null;
    }
}

function Notice({ children, warning = false }) {
    const Icon = warning ? AlertTriangle : Info;

    return (
        <div className={
            `bank-notice ${warning ? 'bank-warning' : ''}`
        }>
            <Icon size={19} />
            <span>{children}</span>
        </div>
    );
}

function Loading({ label }) {
    return (
        <div className="bank-loading" role="status">
            <LoaderCircle
                size={22}
                className="bank-spinner"
            />
            {label}
        </div>
    );
}

function Provenance({ value }) {
    const isSynthetic = synthetic(value);

    return (
        <span className={
            `bank-tag ${
                isSynthetic ? 'bank-tag-warning' : ''
            }`
        }>
            {isSynthetic
                ? 'Simulation non officielle'
                : 'Donnée documentaire'}
        </span>
    );
}

function SourceCard({ source }) {
    const url = safeUrl(source.url);

    return (
        <article className="bank-source">
            <FileText size={21} />
            <div>
                <strong>
                    {source.title || source.source_id}
                </strong>

                <p className="bank-muted">
                    {source.source_id}
                    {source.institution
                        ? ` · ${source.institution}`
                        : ''}
                </p>

                {source.collection_date && (
                    <p className="bank-muted">
                        Collecte : {source.collection_date}
                    </p>
                )}

                {source.information_covered && (
                    <p>{source.information_covered}</p>
                )}

                {source.limitations && (
                    <p className="bank-muted">
                        {source.limitations}
                    </p>
                )}

                <Provenance value={source.is_synthetic} />

                {url && (
                    <a
                        href={url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="bank-source-link"
                    >
                        Consulter la source
                        <ExternalLink size={14} />
                    </a>
                )}
            </div>
        </article>
    );
}

export function CatalogPage() {
    const [catalog, setCatalog] = useState(null);
    const [error, setError] = useState('');
    const [duration, setDuration] = useState('');
    const [category, setCategory] = useState('');

    useEffect(() => {
        let active = true;

        getCatalog()
            .then(result => {
                if (result.status !== 'ok') {
                    throw new Error(
                        result.message ||
                        'Catalogue indisponible.'
                    );
                }

                if (active) {
                    setCatalog(result);
                }
            })
            .catch(err => {
                if (active) {
                    setError(err.message);
                }
            });

        return () => {
            active = false;
        };
    }, []);

    const plans = catalog?.savings_plans || [];

    const durations = useMemo(
        () => [...new Set(
            plans.map(p => p.savings_duration_months)
        )].sort((a, b) => Number(a) - Number(b)),
        [plans]
    );

    const categories = useMemo(
        () => [...new Set(
            plans.map(p => p.category)
        )].filter(Boolean),
        [plans]
    );

    const filteredPlans = plans.filter(plan =>
        (!duration ||
            String(plan.savings_duration_months) === duration)
        &&
        (!category || plan.category === category)
    );

    return (
        <section className="bank-page">

            <header className="bank-heading">
                <div className="bank-heading-icon">
                    <Landmark size={26} />
                </div>

                <div>
                    <h1>Catalogue bancaire</h1>
                    <p>
                        Produits immobiliers et données
                        documentées de BH Bank.
                    </p>
                </div>
            </header>

            <Notice>
                Le catalogue repose sur le corpus collecté.
                Il ne constitue ni une offre bancaire actuelle
                ni une décision d'octroi de crédit.
            </Notice>

            {error && (
                <div role="alert">
                    <Notice warning>{error}</Notice>
                </div>
            )}

            {!catalog && !error && (
                <Loading label="Chargement du catalogue..." />
            )}

            {catalog && (
                <>
                    <div className="bank-stats">
                        <article className="bank-card">
                            <span>Banque documentée</span>
                            <strong>{catalog.bank}</strong>
                        </article>

                        <article className="bank-card">
                            <span>Tranches de simulation</span>
                            <strong>
                                {catalog.credit_rates.length}
                            </strong>
                        </article>

                        <article className="bank-card">
                            <span>Combinaisons PEL</span>
                            <strong>{plans.length}</strong>
                        </article>
                    </div>

                    <article className="bank-card">
                        <h2>Crédit Direct</h2>

                        <Notice warning>
                            Grille de taux indicatifs.
                            Ces taux sont utilisés uniquement pour les
                            simulations et ne sont pas des taux bancaires officiels.
                        </Notice>

                        <div className="bank-table-wrap">
                            <table className="bank-table">
                                <thead>
                                    <tr>
                                        <th>Montant minimum</th>
                                        <th>Montant maximum</th>
                                        <th>Durée (mois)</th>
                                        <th>Taux nominal supposé</th>
                                        <th>Provenance</th>
                                    </tr>
                                </thead>

                                <tbody>
                                    {catalog.credit_rates.map(
                                        rate => (
                                            <tr key={rate.rate_id}>
                                                <td>
                                                    {money(
                                                        rate.min_amount_tnd
                                                    )}
                                                </td>
                                                <td>
                                                    {money(
                                                        rate.max_amount_tnd
                                                    )}
                                                </td>
                                                <td>
                                                    {rate.min_duration_months}
                                                    {' – '}
                                                    {rate.max_duration_months}
                                                </td>
                                                <td>
                                                    {percent(
                                                        rate.annual_nominal_rate_pct
                                                    )}
                                                </td>
                                                <td>
                                                    <Provenance
                                                        value={rate.is_synthetic}
                                                    />
                                                    <small>
                                                        {rate.source_id}
                                                    </small>
                                                </td>
                                            </tr>
                                        )
                                    )}
                                </tbody>
                            </table>
                        </div>
                    </article>

                    <article className="bank-card">
                        <h2>Plan Épargne Logement (PEL)</h2>

                        <p className="bank-muted">
                            Combinaisons d'épargne, de crédit normal
                            et de crédit complémentaire issues
                            du corpus documentaire.
                        </p>

                        <div className="bank-filters">
                            <label>
                                Durée d'épargne

                                <select
                                    value={duration}
                                    onChange={e =>
                                        setDuration(e.target.value)
                                    }
                                >
                                    <option value="">
                                        Toutes les durées
                                    </option>

                                    {durations.map(value => (
                                        <option
                                            key={value}
                                            value={value}
                                        >
                                            {value} mois
                                        </option>
                                    ))}
                                </select>
                            </label>

                            <label>
                                Catégorie

                                <select
                                    value={category}
                                    onChange={e =>
                                        setCategory(e.target.value)
                                    }
                                >
                                    <option value="">
                                        Toutes les catégories
                                    </option>

                                    {categories.map(value => (
                                        <option
                                            key={value}
                                            value={value}
                                        >
                                            {value}
                                        </option>
                                    ))}
                                </select>
                            </label>
                        </div>

                        <p className="bank-muted">
                            {filteredPlans.length} combinaison(s)
                            sur {plans.length}
                        </p>

                        <div className="bank-table-wrap">
                            <table className="bank-table">
                                <thead>
                                    <tr>
                                        <th>Catégorie</th>
                                        <th>Épargne (mois)</th>
                                        <th>Épargne mensuelle min.</th>
                                        <th>Épargne totale min.</th>
                                        <th>Crédit normal</th>
                                        <th>Taux normal</th>
                                        <th>Crédit complémentaire</th>
                                        <th>Taux complémentaire</th>
                                        <th>Remboursement max.</th>
                                        <th>Source</th>
                                    </tr>
                                </thead>

                                <tbody>
                                    {filteredPlans.map(plan => (
                                        <tr key={plan.plan_id}>
                                            <td>{plan.category}</td>
                                            <td>
                                                {plan.savings_duration_months}
                                            </td>
                                            <td>
                                                {money(
                                                    plan.min_monthly_savings_tnd
                                                )}
                                            </td>
                                            <td>
                                                {money(
                                                    plan.min_total_savings_tnd
                                                )}
                                            </td>
                                            <td>
                                                {money(plan.normal_credit_tnd)}
                                            </td>
                                            <td>
                                                {percent(
                                                    plan.normal_annual_rate_pct
                                                )}
                                            </td>
                                            <td>
                                                {money(
                                                    plan.complementary_credit_tnd
                                                )}
                                            </td>
                                            <td>
                                                {percent(
                                                    plan.complementary_annual_rate_pct
                                                )}
                                            </td>
                                            <td>
                                                {plan.max_repayment_months}
                                                {' mois'}
                                            </td>
                                            <td>
                                                <Provenance
                                                    value={plan.is_synthetic}
                                                />
                                                <small>{plan.source_id}</small>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>

                        {!filteredPlans.length && (
                            <p>Aucune combinaison correspondante.</p>
                        )}

                        <Notice>
                            Les montants affichés ne constituent pas
                            une validation de l'éligibilité personnelle.
                            Le crédit complémentaire dépend des
                            conditions applicables au produit.
                        </Notice>
                    </article>

                    <article className="bank-card">
                        <h2>Sources et provenance</h2>

                        <div className="bank-sources">
                            {catalog.sources.map(source => (
                                <SourceCard
                                    key={source.source_id}
                                    source={source}
                                />
                            ))}
                        </div>
                    </article>
                </>
            )}
        </section>
    );
}

export function DocumentsPage() {
    const [query, setQuery] = useState('');
    const [reference, setReference] = useState('');
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState('');

    async function executeSearch(event) {
        event.preventDefault();

        if (!query.trim() || loading) return;

        setLoading(true);
        setResult(null);
        setError('');

        try {
            const response = await searchDocuments(
                query.trim(),
                reference
            );

            setResult(response);
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }

    const data = result?.data;
    const passages = Array.isArray(data?.passages)
        ? data.passages
        : [];

    return (
        <section className="bank-page">
            <header className="bank-heading">
                <div className="bank-heading-icon">
                    <Search size={26} />
                </div>

                <div>
                    <h1>Recherche documentaire</h1>

                    <p>
                        Explorez directement le corpus
                        documentaire de CreditAI.
                    </p>
                </div>
            </header>

            <Notice>
                La recherche retourne des passages candidats.
                Leur présence ne garantit pas qu'ils répondent
                intégralement à la question.
            </Notice>

            <form
                className="bank-card bank-search-form"
                onSubmit={executeSearch}
            >
                <label>
                    Question documentaire

                    <textarea
                        required
                        maxLength={4000}
                        rows={3}
                        value={query}
                        onChange={e => setQuery(e.target.value)}
                        placeholder={
                            'Ex. Quelle est la durée maximale du Crédit Direct ?'
                        }
                    />
                </label>

                <label>
                    Référence exacte (facultative)

                    <input
                        maxLength={500}
                        value={reference}
                        onChange={e =>
                            setReference(e.target.value)
                        }
                        placeholder="Ex. Le Credit Direct"
                    />
                </label>

                <div className="bank-examples">
                    {[
                        'Durée maximale du Crédit Direct',
                        'Conditions du plan épargne logement',
                        'Documents nécessaires au crédit habitat',
                    ].map(example => (
                        <button
                            type="button"
                            key={example}
                            disabled={loading}
                            onClick={() => {
                                setQuery(example);
                                setReference('');
                            }}
                        >
                            {example}
                        </button>
                    ))}
                </div>

                <button
                    className="bank-primary"
                    type="submit"
                    disabled={loading || !query.trim()}
                >
                    <Search size={19} />
                    Rechercher dans les documents
                </button>
            </form>

            {loading && (
                <Loading label="Recherche et reranking des passages..." />
            )}

            {error && (
                <div role="alert">
                    <Notice warning>{error}</Notice>
                </div>
            )}

            {result && result.status !== 'ok' && (
                <Notice warning>
                    Recherche non aboutie.
                    {' '}
                    {result.status}
                    {' — '}
                    {result.message}
                </Notice>
            )}

            {result?.status === 'ok' && (
                <>
                    <div className="bank-stats">
                        <article className="bank-card">
                            <span>Passages retrouvés</span>
                            <strong>{passages.length}</strong>
                        </article>

                        <article className="bank-card">
                            <span>Mode de recherche</span>
                            <strong className="bank-stat-text">
                                {data?.retrieval_mode || 'Non renseigné'}
                            </strong>
                        </article>

                        <article className="bank-card">
                            <span>Type de score</span>
                            <strong className="bank-stat-text">
                                {data?.score_type || 'Non renseigné'}
                            </strong>
                        </article>
                    </div>

                    {data?.answerability_verified !== true && (
                        <Notice warning>
                            Suffisance des preuves non vérifiée :
                            ces passages ne sont pas encore
                            une réponse validée.
                        </Notice>
                    )}

                    {!passages.length && (
                        <Notice>
                            Aucun passage retrouvé.
                        </Notice>
                    )}

                    {passages.map((passage, index) => (
                        <article
                            className="bank-card bank-passage"
                            key={passage.chunk_id || index}
                        >
                            <div className="bank-passage-header">
                                <h2>
                                    <FileText size={19} />
                                    Passage {index + 1}
                                </h2>

                                <span className="bank-tag">
                                    Score : {
                                        typeof passage.score === 'number'
                                            ? passage.score.toFixed(4)
                                            : passage.score ?? '—'
                                    }
                                </span>
                            </div>

                            <div className="bank-identifiers">
                                <span>
                                    Source : {passage.source_id}
                                </span>

                                <span>
                                    Document : {passage.document_id}
                                </span>

                                <span>
                                    Chunk : {passage.chunk_id}
                                </span>
                            </div>

                            <p className="bank-passage-text">
                                {passage.text}
                            </p>
                        </article>
                    ))}

                    {Array.isArray(result.sources) &&
                        result.sources.length > 0 && (
                        <article className="bank-card">
                            <h2>Sources retrouvées</h2>

                            <div className="bank-sources">
                                {result.sources.map(
                                    (source, index) => (
                                        <SourceCard
                                            key={
                                                `${source.source_id}-${index}`
                                            }
                                            source={source}
                                        />
                                    )
                                )}
                            </div>
                        </article>
                    )}
                </>
            )}
        </section>
    );
}
