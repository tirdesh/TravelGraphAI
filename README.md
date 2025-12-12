# Travel Recommendation System with Knowledge Graphs and LLMs

An intelligent travel recommendation platform leveraging Neo4j knowledge graphs, Snowflake data warehouse, and LLM-powered natural language interfaces.

## 🎯 Project Overview

This system uses **triple validation methodology** to extract and validate travel data, creating a comprehensive knowledge graph of Massachusetts attractions. It combines Graph RAG (Retrieval-Augmented Generation) with LLMs to provide personalized travel recommendations and intelligent query capabilities.

### Key Features

- 🗺️ **Knowledge Graph**: 57,877 nodes, 55,131+ relationships across 352 cities
- 🤖 **AI-Powered Chat**: Natural language travel assistant using Graph RAG
- 💬 **Cypher Generation**: Convert natural language to Neo4j queries
- 📊 **Travel Insights**: Analytics and visualizations
- 📅 **Day Trip Planner**: Interactive itinerary builder with maps
- 🔐 **User Authentication**: Secure login and trip management

## 🏗️ Architecture

- **Frontend**: Streamlit
- **Graph Database**: Neo4j (Knowledge Graph)
- **Data Warehouse**: Snowflake (User data, LLM hosting)
- **AI/ML**: Snowflake Cortex (Mistral-Large2), LangChain
- **Visualization**: Plotly

## 📊 Data Scale

- **Cities**: 352
- **Attractions**: 19,883
- **Total Nodes**: 57,877
- **Relationships**: 55,131+
- **Node Types**: Restaurant, Park, Museum, Beach, Historic, Theatre, and more

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- Neo4j Database
- Snowflake Account
- Git

### Installation

1. **Clone the repository**
```bash
git clone <your-repo-url>
cd Travel-Recommend
```

2. **Create virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure secrets**
Create `.streamlit/secrets.toml` with your credentials:
```toml
[neo4j]
uri = "your-neo4j-uri"
username = "your-username"
password = "your-password"

[snowflake]
account = "your-account"
user = "your-user"
# Add other Snowflake credentials
```

5. **Run the application**
```bash
streamlit run app.py
```

## 📁 Project Structure

```
Travel-Recommend/
├── app.py                          # Main application entry point
│
├── pages/                          # Streamlit pages (6 pages)
│   ├── 1_🏠_Dashboard.py          # User dashboard
│   ├── 2_💬_Travel_Assistant.py   # AI chat interface
│   ├── 3_💡_KG_Assistant.py       # Knowledge graph explorer
│   ├── 4_🤖_AI_Cypher_Chat.py     # Natural language to Cypher
│   ├── 5_📊_Travel_Insights.py    # Analytics & visualizations
│   └── 6_📅_Day_Trip_Planner.py   # Interactive trip planner
│
├── src/                            # Core application modules
│   ├── connections.py              # Database connection management
│   └── graph_rag.py                # Graph RAG engine
│
├── utils/                          # Utility functions
│   ├── __init__.py
│   ├── auth_utils.py               # User authentication
│   ├── llm_utils.py                # LLM integration & Cypher generation
│   ├── neo4j_utils.py              # Neo4j helper functions
│   ├── settings_manager.py         # Application settings
│   └── visualization.py            # Graph visualization utilities
│
├── sql/                            # SQL scripts for Snowflake
│   ├── create_user_trips_table.sql
│   ├── insert_sample_users_and_trips.sql
│   ├── verify_sample_data.sql
│   └── verify_saved_trips.sql
│
├── config/                         # Configuration & setup scripts
│   ├── generate_keys.py            # Generate RSA keys
│   ├── generate_snowflake_keys.ps1 # PowerShell key generation
│   └── generate_password_hashes.py # Password hash generator
│
├── tests/                          # Test files
│   ├── test_auth.py                # Authentication tests
│   └── test_password_verification.py
│
├── docs/                           # Documentation
│   ├── TECHNICAL_DOCUMENTATION.md  # Complete technical docs
│   ├── PROJECT_MANAGEMENT.md       # Team & project management
│   ├── NEO4J_SCHEMA_REFERENCE.md   # Knowledge graph schema
│   ├── QUERY_RESULTS_SUMMARY.md    # Query examples
│   ├── MANUAL_KEY_SETUP.md         # Key setup guide
│   ├── SNOWFLAKE_KEYPAIR_SETUP.md  # Snowflake auth setup
│   └── SNOWFLAKE_SETUP_GUIDE.md    # Snowflake configuration
│
├── .streamlit/                     # Streamlit configuration
│   └── secrets.toml                # Credentials (not in repo)
│
├── Frontend Wireframe References/  # UI design references
│
├── .gitignore                      # Git ignore rules
├── README.md                       # This file
└── requirements.txt                # Python dependencies
```

## 🎓 Academic Project

This project was developed as part of a graduate-level course on LLMs and Knowledge Graphs.

**Team Members**:
- **Hotragn** - Lead Developer (Research, Triple Validation, Graph RAG, AI Integration)
- **Tirdesh** - Backend Engineer (Snowflake, Authentication, Data Processing)
- **Amantha** - Frontend Developer (UI/UX, Visualizations, All 6 Pages)

**Timeline**:
- **Phase 1** (Sep 15 - Oct 22): Research & Triple Validation Implementation
- **Phase 2** (Oct 23 - Nov 10): End-to-End System Development
- **Phase 3** (Nov 11 - Dec 11): Testing & Refinement
- **Phase 4** (Dec 12): Final Presentation

## 📚 Documentation

- [Technical Documentation](./docs/TECHNICAL_DOCUMENTATION.md) - Complete system architecture and design
- [Project Management](./docs/PROJECT_MANAGEMENT.md) - Team roles, timeline, and Git workflow
- [Neo4j Schema Reference](./docs/NEO4J_SCHEMA_REFERENCE.md) - Knowledge graph schema
- [Setup Guides](./docs/) - Configuration and deployment guides

## 🔧 Technologies Used

- **Python 3.14**
- **Streamlit 1.40.2** - Web framework
- **Neo4j 5.x** - Graph database
- **Snowflake** - Data warehouse & LLM hosting
- **LangChain 0.3.13** - LLM framework
- **Plotly 5.24.1** - Visualizations
- **Pandas 2.2.3** - Data processing

## 🌟 Key Achievements

- ✅ Implemented triple validation for data extraction
- ✅ Built comprehensive knowledge graph with 57,877 nodes
- ✅ Developed Graph RAG engine for contextual AI responses
- ✅ Created dynamic Cypher query generation from natural language
- ✅ Implemented spatial proximity queries (point.distance)
- ✅ Built 6 fully functional interactive pages

## 🔒 Security Notes

**Important**: Never commit sensitive files to the repository:
- `.streamlit/secrets.toml` - Contains database credentials
- `*.pem`, `*.key` - RSA private keys
- `.env` files - Environment variables

These are already excluded in `.gitignore`.

## 📝 License

[Specify your license here - MIT, Apache 2.0, etc.]

## 🙏 Acknowledgments

- Research based on LLM+KG papers on triple validation methodology
- Neo4j for graph database technology
- Snowflake for Cortex LLM integration
- OpenStreetMap for attraction data

## 📞 Contact

For questions or collaboration:
- **GitHub**: [Your GitHub Profile]
- **Email**: [Your Email]
- **Project Team**: Hotragn, Tirdesh, Amantha

---

**Last Updated**: December 2024  
**Version**: 1.0.0  
**Status**: ✅ Production Ready
