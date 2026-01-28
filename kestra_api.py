"""
Module d'interaction avec l'API Kestra - BASIC AUTH
Version simplifiée qui utilise HTTP Basic Authentication
"""

import requests
import time
import json
from datetime import datetime

class KestraAPI:
    """Client pour interagir avec l'API Kestra avec Basic Auth"""
    
    def __init__(self, url, namespace, username=None, password=None):
        self.url = url.rstrip('/')
        self.namespace = namespace
        self.api_url = f"{self.url}/api/v1"
        
        # Créer une session avec Basic Auth
        self.session = requests.Session()
        if username and password:
            self.session.auth = (username, password)
            print(f"✅ Basic Auth configuré pour {username}")
    
    def execute_workflow(self, workflow_id, inputs=None):
        """Exécute un workflow Kestra"""
        try:
            # ⭐ CORRECTION : Ajout de /main/ dans l'URL
            exec_url = f"{self.api_url}/main/executions/{self.namespace}/{workflow_id}"
            
            # ⭐ CORRECTION : Utiliser files= pour forcer multipart/form-data
            # Kestra exige multipart/form-data, pas application/x-www-form-urlencoded
            files_data = {}
            if inputs:
                for key, value in inputs.items():
                    # Convertir les valeurs en strings pour multipart
                    files_data[key] = (None, str(value))
            
            response = self.session.post(exec_url, files=files_data)
            
            if response.status_code not in [200, 201]:
                return {
                    'status': 'FAILED',
                    'error': f"HTTP {response.status_code}: {response.text}"
                }
            
            execution_data = response.json()
            execution_id = execution_data.get('id')
            
            result = self._wait_for_completion(execution_id, timeout=300)
            return result
        
        except Exception as e:
            return {
                'status': 'FAILED',
                'error': str(e)
            }
    
    def _wait_for_completion(self, execution_id, timeout=300):
        """Attend la fin de l'exécution"""
        start_time = time.time()
        # ⭐ CORRECTION : Ajout de /main/ dans l'URL
        status_url = f"{self.api_url}/main/executions/{execution_id}"
        
        while time.time() - start_time < timeout:
            try:
                response = self.session.get(status_url)
                
                if response.status_code != 200:
                    time.sleep(2)
                    continue
                
                data = response.json()
                state = data.get('state', {}).get('current')
                
                if state in ['SUCCESS', 'FAILED', 'KILLED']:
                    return self._parse_execution_result(data)
                
                time.sleep(2)
            
            except Exception:
                time.sleep(2)
        
        return {
            'status': 'TIMEOUT',
            'error': 'Timeout après 5 minutes'
        }
    
    def _parse_execution_result(self, data):
        """Parse le résultat"""
        state = data.get('state', {}).get('current', 'UNKNOWN')
        
        result = {
            'status': state,
            'execution_id': data.get('id'),
            'started_at': data.get('state', {}).get('startDate'),
            'duration': data.get('state', {}).get('duration'),
        }
        
        outputs = data.get('outputs', {})
        
        # DEBUG : Afficher les outputs bruts
        print("=" * 60)
        print("🔍 DEBUG OUTPUTS KESTRA:")
        print(json.dumps(outputs, indent=2, default=str))
        print("=" * 60)
        
        if outputs:
            result['output'] = self._extract_agent_output(outputs)
            
            # DEBUG : Afficher ce qui a été extrait
            print("🔍 OUTPUT EXTRAIT:")
            print(json.dumps(result['output'], indent=2, default=str))
            print("=" * 60)
        
        if state == 'FAILED':
            result['error'] = self._extract_error(data)
        
        return result
    
    def _extract_agent_output(self, outputs):
        """Extrait les outputs des agents depuis Kestra"""
        agent_output = {}
        
        # Méthode 1 : Outputs directs (recommendations, kpis, summary, etc.)
        if 'recommendations' in outputs:
            agent_output['recommendations'] = outputs['recommendations']
        
        if 'kpis' in outputs:
            agent_output['kpis'] = outputs['kpis']
        
        if 'summary' in outputs:
            agent_output['summary'] = outputs['summary']
        
        # Méthode 2 : Si les outputs sont dans un objet 'result'
        if 'result' in outputs:
            try:
                if isinstance(outputs['result'], str):
                    result_data = json.loads(outputs['result'])
                    agent_output.update(result_data)
                elif isinstance(outputs['result'], dict):
                    agent_output.update(outputs['result'])
            except:
                pass
        
        # Méthode 3 : Parser tous les outputs pour trouver recommendations/kpis
        for key, value in outputs.items():
            if isinstance(value, list) and 'recommendations' not in agent_output:
                if value and isinstance(value[0], dict) and 'title' in value[0]:
                    agent_output['recommendations'] = value
            elif isinstance(value, dict):
                if 'kpis' not in agent_output and any(k in str(value) for k in ['Score', 'Total', 'Count']):
                    agent_output['kpis'] = value
        
        return agent_output
    
    def _extract_error(self, data):
        """Extrait l'erreur"""
        tasks = data.get('taskRunList', [])
        for task in tasks:
            if task.get('state', {}).get('current') == 'FAILED':
                attempts = task.get('attempts', [])
                if attempts:
                    return attempts[-1].get('state', {}).get('message', 'Erreur inconnue')
        
        return "Erreur d'exécution"
    
    def list_executions(self, limit=10):
        """Liste les exécutions du namespace"""
        try:
            # ⭐ CORRECTION : Ajout de /main/ dans l'URL
            list_url = f"{self.api_url}/main/executions/search"
            params = {
                'namespace': self.namespace,
                'size': limit
            }
            
            print(f"🔍 Requête: GET {list_url}")
            print(f"   Params: {params}")
            
            response = self.session.get(list_url, params=params)
            
            print(f"   Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                results = data.get('results', data.get('executions', []))
                print(f"   ✅ {len(results)} exécution(s) trouvée(s)")
                return results
            
            print(f"   ❌ Erreur: {response.text[:200]}")
            return []
        
        except Exception as e:
            print(f"❌ Exception: {e}")
            return []


class KestraSimulator:
    """Simulateur pour tests sans API"""
    
    def execute_workflow(self, workflow_id, inputs=None):
        """Simule l'exécution"""
        import random
        
        time.sleep(1)
        
        recommendations = []
        for i in range(random.randint(2, 5)):
            recommendations.append({
                'title': f"Recommandation {i+1} - {workflow_id}",
                'priority': random.choice(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']),
                'category': random.choice(['cost_optimization', 'risk_mitigation', 'revenue_growth']),
                'estimated_value': random.randint(1000, 50000),
                'confidence_score': round(random.uniform(0.6, 0.95), 2) * 100,
                'description': f"Description simulée {i+1}"
            })
        
        kpis = {
            'Score': round(random.uniform(60, 95), 1),
            'Confiance': f"{random.randint(70, 95)}%",
            'Impact': f"{random.randint(5, 25)}K€"
        }
        
        return {
            'status': 'SUCCESS',
            'execution_id': f"sim_{workflow_id}_{int(time.time())}",
            'started_at': datetime.now().isoformat(),
            'duration': random.randint(30, 120) * 1000,
            'output': {
                'recommendations': recommendations,
                'kpis': kpis
            }
        }
    
    def list_executions(self, limit=10):
        """Liste vide en simulation"""
        return []