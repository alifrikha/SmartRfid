# Smart Intake

**Smart Intake** est une application web d'administration pour un flux de réception de produits assisté par **IA caméra / RFID**. Elle permet de visualiser l'inventaire, de suivre les événements de l'agent en temps réel et de gérer les cas de saisie incomplète ou de lecture ambiguë depuis une interface claire en français.

## Fonctionnalités

- **Tableau de bord administrateur** avec KPI (produits, stock total, ajouts récents, état de l'agent).
- **Gestion des produits** : liste, recherche/filtre, ajout, suppression, incrément de stock.
- **Bannière de notification** en 3 états métier :
  1. `Veuillez repositionner la pièce : elle n'est pas claire` (avertissement / pièce floue)
  2. `Remplir les informations` (information / données partielles)
  3. `Success : Produit ajouté` (succès / produit enregistré)
- **Historique** chronologique des actions et notifications.
- **Simulation / test** : boutons pour déclencher les 3 cas et endpoint API pour un script caméra/IA externe.
- **Persistance SQLite** : base créée et initialisée automatiquement au démarrage (10 produits de démonstration).

## Architecture du projet

```text
.
├── app.py                  # Application FastAPI (routes HTML + API JSON)
├── database.py             # Couche SQLite : schéma, seed, requêtes, état agent
├── templates/
│   └── index.html          # Interface (Jinja2) : 4 sections + bannière d'état
├── static/
│   ├── styles.css          # Styles responsive (navigation latérale gauche)
│   └── app.js              # Interactions UI, appels API, polling d'état (4 s)
├── simulate_agent.py       # Exemple de script externe simulant l'agent caméra/IA
├── start_server.bat        # Lancement serveur (Windows)
├── start_server_hidden.vbs # Lancement silencieux (Windows)
├── requirements.txt        # Dépendances Python
├── .gitignore
└── README.md
```

### Composants techniques

| Couche | Technologie |
|---|---|
| Backend | Python, FastAPI |
| Templates | Jinja2 |
| Base de données | SQLite (`sqlite3`) |
| Frontend | HTML, CSS, JavaScript (vanilla) |
| Serveur ASGI | Uvicorn |

### Modèle de données (SQLite)

- `products` : `id`, `name`, `sku_or_rfid`, `category`, `quantity`, `price`, `status`, `created_at`
- `history_logs` : `id`, `event_type`, `message`, `product_name`, `created_at`
- `agent_state` : état courant de la bannière (singleton), mis à jour à chaque événement

## Prérequis

- Python 3.10+ (recommandé : 3.12)
- `pip`

## Installation et lancement

```bash
# 1. Cloner le dépôt
git clone https://github.com/alifrikha/REPO_NAME.git
cd REPO_NAME

# 2. Créer et activer un environnement virtuel
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Windows (cmd)
.venv\Scripts\activate.bat
# macOS / Linux
# source .venv/bin/activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Lancer le serveur
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Puis ouvrir : [http://127.0.0.1:8000](http://127.0.0.1:8000)

> La base `products.db` est créée automatiquement au premier démarrage et contient 10 produits de démonstration. Elle est ignorée par Git (données locales).

### Lancement rapide (Windows)

- Double-cliquer sur `start_server.bat`, ou exécuter `start_server_hidden.vbs` pour un lancement silencieux.

## API (extrait)

| Méthode | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Tableau de bord |
| `GET` | `/api/health` | Santé de l'application |
| `GET` | `/api/products?q=` | Lister / rechercher les produits |
| `POST` | `/api/products` | Ajouter un produit |
| `DELETE` | `/api/products/{id}` | Supprimer un produit |
| `POST` | `/api/products/{id}/increment` | Incrémenter le stock |
| `GET` | `/api/state` | État courant de la bannière |
| `POST` | `/api/agent-event` | Recevoir un événement agent (caméra/IA/RFID) |
| `GET` | `/api/logs` | Historique des événements |

### Exemple : pousser un événement agent

```bash
curl -X POST http://127.0.0.1:8000/api/agent-event \
  -H "Content-Type: application/json" \
  -d '{"event_type":"unclear_piece","product_name":"Pièce #42"}'
```

Types acceptés : `unclear_piece`, `missing_info`, `product_added`, `ready` (alias : `reposition`, `partial`, `success`, `reset`).

Un script d'exemple est fourni :

```bash
python simulate_agent.py unclear_piece
```

## Sécurité / bonnes pratiques

- Aucune clé API ni secret n'est requis par le projet.
- Le fichier `.env` (s'il est utilisé ultérieurement) est ignoré par Git ; prévoir un `.env.example` sans valeurs sensibles.
- La base SQLite locale (`*.db`) est exclue du versionnement.
- Les entrées utilisateur sont validées côté serveur avant insertion.

## Licence

Projet académique / démonstration interne.
