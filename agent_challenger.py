"""
🎮 AGENT CHALLENGER - Interface de test multi-agents IA
Version COMPLÈTE avec lecture PostgreSQL
"""

# ⭐ CHARGEMENT DES VARIABLES D'ENVIRONNEMENT
from dotenv import load_dotenv
import os

load_dotenv()  # Charge le fichier .env

import streamlit as st
import pg8000.native
import pandas as pd
import json
import yaml
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
from kestra_api import KestraAPI, KestraSimulator
import time

# Configuration de la page
st.set_page_config(
    page_title="🎮 Agent Challenger",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Chargement de la configuration
@st.cache_resource
def load_config():
    with open('config.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

config = load_config()

# Fonction pour créer une connexion fraîche (pas de cache)
def get_fresh_connection():
    """Crée une nouvelle connexion PostgreSQL"""
    try:
        conn = pg8000.native.Connection(
            host=config['database']['host'].strip(),
            port=config['database']['port'],
            database=config['database']['database'],
            user=config['database']['user'],
            password=config['database']['password']
        )
        return conn
    except Exception as e:
        st.error(f"❌ Erreur connexion DB: {e}")
        return None

# Initialisation Kestra
@st.cache_resource
def get_kestra_client():
    """Initialise le client Kestra"""
    if config['kestra']['api_enabled']:
        # ⭐ CHARGEMENT DEPUIS .ENV
        kestra_user = os.getenv('KESTRA_ID')
        kestra_pass = os.getenv('KESTRA_SECRET')
        
        if not kestra_user or not kestra_pass:
            st.error("⚠️ KESTRA_ID ou KESTRA_SECRET manquant dans le fichier .env")
            return KestraSimulator()
        
        return KestraAPI(
            url=config['kestra']['url'],
            namespace=config['kestra']['namespace'],
            username=kestra_user,
            password=kestra_pass
        )
    else:
        return KestraSimulator()

kestra = get_kestra_client()
is_simulation = not config['kestra']['api_enabled']

# Mapping agent_id
AGENT_MAPPING = {
    "Orchestrateur": 7,
    "Customer Success": 1,
    "Prédictif": 2,
    "Achats": 3,
    "Prospection": 4,
    "RH": 5,
    "Pricing": 6
}

def display_agent_specific_data(conn, agent_id, output_id, agent_name):
    """Affiche les données spécifiques de chaque agent"""
    
    try:
        if agent_name == "Prospection":
            # Leads table
            query = """
                SELECT company_name, qualification_level, lead_score, potential_value
                FROM lead_insights
                WHERE output_id = :output_id
                ORDER BY lead_score DESC
            """
            results = conn.run(query, output_id=output_id)
            if results:
                df = pd.DataFrame(results, columns=['Entreprise', 'Qualification', 'Score', 'Valeur potentielle'])
                st.dataframe(df, width="stretch")
        
        elif agent_name == "Achats":
            query = """
                SELECT supplier_name, category, performance_score, risk_level, monthly_spend
                FROM purchase_recommendations
                WHERE output_id = :output_id
                ORDER BY performance_score DESC
            """
            results = conn.run(query, output_id=output_id)
            if results:
                df = pd.DataFrame(results, columns=['Fournisseur', 'Catégorie', 'Score', 'Risque', 'Dépenses mensuelles'])
                st.dataframe(df, width="stretch")
        
        elif agent_name == "RH":
            query = """
                SELECT employee_name, department, satisfaction_score, turnover_risk_level, is_high_performer
                FROM hr_insights
                WHERE output_id = :output_id
                ORDER BY satisfaction_score ASC
            """
            results = conn.run(query, output_id=output_id)
            if results:
                df = pd.DataFrame(results, columns=['Employé', 'Département', 'Satisfaction', 'Risque turnover', 'High performer'])
                st.dataframe(df, width="stretch")
        
        elif agent_name == "Prédictif":
            query = """
                SELECT metric_name, current_value, predicted_value, variation_percent, confidence_score
                FROM predictions
                WHERE output_id = :output_id
                ORDER BY ABS(variation_percent) DESC
            """
            results = conn.run(query, output_id=output_id)
            if results:
                df = pd.DataFrame(results, columns=['Métrique', 'Valeur actuelle', 'Prédiction', 'Variation %', 'Confiance'])
                st.dataframe(df, width="stretch")
        
        elif agent_name == "Pricing":
            query = """
                SELECT product_name, current_price, optimal_price, competitive_position, revenue_impact
                FROM pricing_strategies
                WHERE output_id = :output_id
                ORDER BY revenue_impact DESC
            """
            results = conn.run(query, output_id=output_id)
            if results:
                df = pd.DataFrame(results, columns=['Produit', 'Prix actuel', 'Prix optimal', 'Position', 'Impact revenue'])
                st.dataframe(df, width="stretch")
        
        elif agent_name == "Customer Success":
            # Afficher raw_output JSON
            query = "SELECT raw_output FROM agent_outputs WHERE output_id = :output_id"
            results = conn.run(query, output_id=output_id)
            if results and results[0][0]:
                raw_data = results[0][0]
                if 'customers' in raw_data:
                    customers = raw_data['customers']
                    if customers:
                        df = pd.DataFrame(customers)
                        st.dataframe(df, width="stretch")
        
        elif agent_name == "Orchestrateur":
            query = """
                SELECT decision_type, title, description, priority_level
                FROM orchestrator_decisions
                WHERE output_id = :output_id
                ORDER BY priority_level
            """
            results = conn.run(query, output_id=output_id)
            if results:
                df = pd.DataFrame(results, columns=['Type', 'Titre', 'Description', 'Priorité'])
                st.dataframe(df, width="stretch")
    
    except Exception as e:
        st.warning(f"Données spécifiques non disponibles: {e}")

# =====================================================
# SIDEBAR
# =====================================================
with st.sidebar:
    st.header("📊 Stats en temps réel")
    
    conn = get_fresh_connection()
    if conn:
        try:
            # Total exécutions
            result = conn.run("SELECT COUNT(*) FROM executions")
            total = result[0][0] if result else 0
            st.metric("Total exécutions", total)
            
            # Taux de succès
            result = conn.run("""
                SELECT ROUND(100.0 * COUNT(CASE WHEN status = 'SUCCESS' THEN 1 END) / NULLIF(COUNT(*), 0), 1)
                FROM executions
            """)
            rate = result[0][0] if result and result[0][0] else 0
            st.metric("Taux de succès", f"{rate}%")
            
            # Recommandations pending
            result = conn.run("SELECT COUNT(*) FROM recommendations WHERE status = 'PENDING'")
            pending = result[0][0] if result else 0
            st.metric("Reco. pending", pending)
            
            conn.close()
        except:
            pass
    
    st.markdown("---")
    st.subheader("ℹ️ Système")
    st.info(f"**Base:** {config['database']['database']}")
    st.info(f"**Kestra:** {'✅ Actif' if not is_simulation else '⚠️ Simulation'}")

# =====================================================
# HEADER
# =====================================================
st.title("🎮 Agent Challenger")
st.markdown("**Système Multi-Agents IA** - Challenge, teste et analyse tes agents intelligents")

if is_simulation:
    st.warning("⚠️ **MODE SIMULATION** - L'API Kestra n'est pas activée")

# =====================================================
# ONGLETS
# =====================================================
tab1, tab2, tab3 = st.tabs(["🎯 Challenge Agents", "📊 Résultats & Historique", "📈 Analytics"])

# =====================================================
# ONGLET 1 : CHALLENGE
# =====================================================
with tab1:
    st.header("🎯 Challenge un agent")
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        agent_names = [agent['name'] for agent in config['agents']]
        selected_agent = st.selectbox("Choisis l'agent à tester", agent_names, label_visibility="collapsed")
    
    with col2:
        agent_config = next(a for a in config['agents'] if a['name'] == selected_agent)
        st.markdown(f"<h1 style='text-align: center;'>{agent_config['icon']}</h1>", unsafe_allow_html=True)
    
    st.info(f"**{agent_config['description']}**")
    
    # Paramètres
    st.subheader("⚙️ Paramètres de test")
    params = {}
    
    if selected_agent == "Customer Success":
        col1, col2, col3 = st.columns(3)
        with col1:
            params['nb_clients'] = st.number_input("Nombre de clients", 1, 100, 3)
        with col2:
            params['seuil_risque'] = st.slider("Seuil de risque (%)", 0, 100, 50)
        with col3:
            params['include_critical'] = st.checkbox("Inclure cas critiques", True)
    
    elif selected_agent == "Prédictif":
        col1, col2 = st.columns(2)
        with col1:
            params['horizon_days'] = st.number_input("Horizon (jours)", 7, 365, 90)
        with col2:
            params['confidence_threshold'] = st.slider("Seuil de confiance", 0.0, 1.0, 0.7)
    
    elif selected_agent == "Prospection":
        col1, col2 = st.columns(2)
        with col1:
            params['nb_leads'] = st.number_input("Nombre de leads", 1, 100, 10)
        with col2:
            params['min_score'] = st.slider("Score minimum", 0, 100, 60)
    
    else:
        st.info("Paramètres par défaut pour cet agent")
    
    st.markdown("---")
    
    if st.button(f"🚀 LANCER {selected_agent.upper()}", type="primary", width="stretch"):
        with st.spinner(f"Exécution de {selected_agent} en cours..."):
            try:
                # Lancer le workflow Kestra
                result = kestra.execute_workflow(
                    workflow_id=agent_config['workflow_id'],
                    inputs=params
                )
                
                if result['status'] == 'SUCCESS':
                    st.success(f"✅ {selected_agent} exécuté avec succès !")
                    
                    # Attendre que les données soient en base
                    with st.spinner("Récupération des résultats depuis PostgreSQL..."):
                        time.sleep(2)
                    
                    # Récupérer depuis PostgreSQL
                    conn = get_fresh_connection()
                    if conn:
                        try:
                            agent_id = AGENT_MAPPING.get(selected_agent)
                            
                            if agent_id:
                                # Dernier output
                                query = """
                                    SELECT ao.output_id, ao.raw_output
                                    FROM agent_outputs ao
                                    WHERE ao.agent_id = :agent_id
                                    ORDER BY ao.output_id DESC
                                    LIMIT 1
                                """
                                results = conn.run(query, agent_id=agent_id)
                                
                                if results:
                                    output_id, raw_output = results[0]
                                    
                                    st.subheader("📋 Résultats")
                                    
                                    # Recommandations
                                    reco_query = """
                                        SELECT title, priority, category, estimated_value, description
                                        FROM recommendations
                                        WHERE output_id = :output_id
                                        ORDER BY 
                                            CASE priority
                                                WHEN 'CRITICAL' THEN 1
                                                WHEN 'HIGH' THEN 2
                                                WHEN 'MEDIUM' THEN 3
                                                ELSE 4
                                            END
                                        LIMIT 10
                                    """
                                    recos = conn.run(reco_query, output_id=output_id)
                                    
                                    if recos:
                                        st.markdown("**💡 Recommandations générées :**")
                                        for rec in recos:
                                            title, priority, category, value, desc = rec
                                            priority_icon = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡", "LOW": "🟢"}.get(priority, "⚪")
                                            with st.expander(f"{priority_icon} {title}"):
                                                col1, col2 = st.columns(2)
                                                with col1:
                                                    st.write(f"**Priorité:** {priority}")
                                                    st.write(f"**Catégorie:** {category}")
                                                with col2:
                                                    st.write(f"**Valeur estimée:** {value:,.0f} €")
                                                if desc:
                                                    st.write(f"**Description:** {desc}")
                                    
                                    # Données spécifiques
                                    st.markdown("---")
                                    st.subheader(f"📊 Données {selected_agent}")
                                    display_agent_specific_data(conn, agent_id, output_id, selected_agent)
                                
                                else:
                                    st.info("Aucun résultat trouvé en base de données")
                            
                            conn.close()
                        
                        except Exception as e:
                            st.error(f"❌ Erreur lecture PostgreSQL: {e}")
                            import traceback
                            st.code(traceback.format_exc())
                
                else:
                    st.error(f"❌ Échec de l'exécution : {result.get('error', 'Erreur inconnue')}")
            
            except Exception as e:
                st.error(f"❌ Erreur : {str(e)}")

# =====================================================
# ONGLET 2 : HISTORIQUE
# =====================================================
with tab2:
    st.header("📊 Résultats & Historique")
    
    conn = get_fresh_connection()
    if conn:
        # Filtres
        col1, col2, col3 = st.columns(3)
        
        with col1:
            filter_agent = st.selectbox("Filtrer par agent", ["Tous"] + agent_names)
        with col2:
            filter_status = st.selectbox("Filtrer par statut", ["Tous", "SUCCESS", "FAILED"])
        with col3:
            filter_days = st.selectbox("Période", [7, 30, 90], format_func=lambda x: f"{x} derniers jours")
        
        # Requête
        query = f"""
            SELECT 
                e.execution_id,
                a.agent_name,
                e.started_at,
                e.status,
                e.duration_seconds,
                COUNT(DISTINCT r.recommendation_id) as recommendations
            FROM executions e
            JOIN agents a ON e.agent_id = a.agent_id
            LEFT JOIN agent_outputs ao ON e.execution_id = ao.execution_id
            LEFT JOIN recommendations r ON ao.output_id = r.output_id
            WHERE e.started_at >= CURRENT_DATE - INTERVAL '{filter_days} days'
        """
        
        if filter_agent != "Tous":
            query += f" AND a.agent_name = '{filter_agent}'"
        if filter_status != "Tous":
            query += f" AND e.status = '{filter_status}'"
        
        query += """
            GROUP BY e.execution_id, a.agent_name, e.started_at, e.status, e.duration_seconds
            ORDER BY e.started_at DESC
            LIMIT 100
        """
        
        try:
            results = conn.run(query)
            if results:
                columns = ['ID Exécution', 'Agent', 'Date', 'Statut', 'Durée (s)', 'Recommandations']
                df = pd.DataFrame(results, columns=columns)
                st.dataframe(df, width="stretch")
                
                # Export CSV
                csv = df.to_csv(index=False)
                st.download_button("📥 Exporter en CSV", csv, "historique.csv", "text/csv")
            else:
                st.info("Aucune exécution trouvée")
        except Exception as e:
            st.error(f"Erreur: {e}")
        
        conn.close()

# =====================================================
# ONGLET 3 : ANALYTICS
# =====================================================
with tab3:
    st.header("📈 Analytics & Performance")
    
    conn = get_fresh_connection()
    if conn:
        # KPIs
        col1, col2, col3, col4 = st.columns(4)
        
        try:
            with col1:
                result = conn.run("SELECT COUNT(*) FROM executions")
                st.metric("Total exécutions", result[0][0] if result else 0)
            
            with col2:
                result = conn.run("SELECT COUNT(*) FROM executions WHERE status = 'SUCCESS'")
                success = result[0][0] if result else 0
                result = conn.run("SELECT COUNT(*) FROM executions")
                total = result[0][0] if result else 1
                st.metric("Taux de succès", f"{(success/total*100):.1f}%")
            
            with col3:
                result = conn.run("SELECT COUNT(*) FROM recommendations")
                st.metric("Recommandations", result[0][0] if result else 0)
            
            with col4:
                result = conn.run("SELECT SUM(estimated_value) FROM recommendations")
                total_value = result[0][0] if result and result[0][0] else 0
                st.metric("Valeur estimée", f"{total_value:,.0f} €")
        except:
            pass
        
        st.markdown("---")
        
        # Graphiques
        col1, col2 = st.columns(2)
        
        with col1:
            # Exécutions par agent
            try:
                results = conn.run("""
                    SELECT a.agent_name, COUNT(*) as count
                    FROM executions e
                    JOIN agents a ON e.agent_id = a.agent_id
                    GROUP BY a.agent_name
                    ORDER BY count DESC
                """)
                if results:
                    df = pd.DataFrame(results, columns=['Agent', 'Exécutions'])
                    fig = px.bar(df, x='Agent', y='Exécutions', title="Exécutions par agent")
                    st.plotly_chart(fig, width="stretch")
            except:
                pass
        
        with col2:
            # Timeline
            try:
                results = conn.run("""
                    SELECT DATE(started_at) as date, COUNT(*) as count
                    FROM executions
                    WHERE started_at >= CURRENT_DATE - INTERVAL '30 days'
                    GROUP BY DATE(started_at)
                    ORDER BY date
                """)
                if results:
                    df = pd.DataFrame(results, columns=['Date', 'Exécutions'])
                    fig = px.line(df, x='Date', y='Exécutions', title="Timeline 30 jours")
                    st.plotly_chart(fig, width="stretch")
            except:
                pass
        
        conn.close()

st.markdown("---")
st.caption("🎮 Agent Challenger v2.0 - Système Multi-Agents IA")