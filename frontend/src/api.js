export async function getHealth() {
  const response = await fetch('/api/health');

  if (!response.ok) {
    throw new Error('Backend indisponible');
  }

  return response.json();
}

export async function sendQuestion(question, threadId) {
  const controller = new AbortController();

  const timeout = setTimeout(
    () => controller.abort(),
    300000
  );

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        question,
        thread_id: threadId,
      }),
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new Error(
        `Erreur du serveur (${response.status})`
      );
    }

    return await response.json();
  } finally {
    clearTimeout(timeout);
  }
}

export async function sendFinancialRequest(endpoint, payload) {
  const routes = {
    simulation: '/api/finance/simulate',
    capacity: '/api/finance/debt-capacity',
  };

  if (!routes[endpoint]) {
    throw new Error('Endpoint financier invalide.');
  }

  const response = await fetch(routes[endpoint], {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error(
      `Requête financière invalide ou indisponible (${response.status}).`
    );
  }

  const result = await response.json();

  if (result.status !== 'ok') {
    throw new Error(
      result.message || 'Le calcul n’a pas pu être effectué.'
    );
  }

  return result;
}


async function catalogRequest(path, options = {}) {
    const response = await fetch(path, options);

    if (!response.ok) {
        throw new Error(
            `Service indisponible (${response.status}).`
        );
    }

    return response.json();
}

export function getCatalog() {
    return catalogRequest('/api/catalog');
}

export function searchDocuments(query, exactReference = '') {
    return catalogRequest('/api/documents/search', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            query,
            exact_reference: exactReference.trim() || null,
        }),
    });
}
