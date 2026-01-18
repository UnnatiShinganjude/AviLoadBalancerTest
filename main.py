
import yaml
import requests
import json
import logging
import concurrent.futures 
import time


logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


def load_config(file_path="config.yaml"):
    with open(file_path, "r") as f:
        return yaml.safe_load(f)


class AviTestFramework:
    def __init__(self, config):
        self.config = config
        self.base_url = config['api']['base_url']
        self.session = requests.Session()
        self.token = None

    def mock_ssh(self):
        print("MOCK_SSH: Connecting to host...")
    
    def mock_rdp(self):
        print("MOCK_RDP: Validating remote connection...")

    
    def authenticate(self):
       
        reg_url = f"{self.base_url}{self.config['api']['endpoints']['register']}"
        creds = {"username": self.config['user']['username'], "password": self.config['user']['password']}
        
        try:
            self.session.post(reg_url, json=creds)
        except Exception as e:
            logging.warning(f"Registration skipped or failed (User might exist): {e}")

       
        login_url = f"{self.base_url}{self.config['api']['endpoints']['login']}"
        response = self.session.post(login_url, json=creds, auth=(creds['username'], creds['password']))
        
        if response.status_code == 200:
            data = response.json()
            self.token = data.get('token')
           
            self.session.headers.update({"Authorization": f"Bearer {self.token}"})
            logging.info("Authentication Successful. Token received.")
        else:
            logging.error(f"Login Failed: {response.text}")
            raise Exception("Authentication Failed")

   
    def pre_fetcher(self):
        logging.info("--- Stage 1: Pre-Fetcher ---")
       
        url = f"{self.base_url}{self.config['api']['endpoints']['virtual_service']}"
        response = self.session.get(url)
        
        if response.status_code == 200:
            data = response.json()
            
            results = data if isinstance(data, list) else data.get('results', [])
            logging.info(f"Fetched {len(results)} Virtual Services.")
            return results
        else:
            logging.error("Failed to fetch resources.")
            return []

   
    def pre_validation(self, vs_list):
        logging.info("--- Stage 2: Pre-Validation ---")
        target_name = self.config['test_data']['target_vs_name']
        target_vs = None

       
        for vs in vs_list:
           
            if vs.get('name') == target_name or vs.get('id') == target_name:
                target_vs = vs
                break
        
        if not target_vs:
            logging.error(f"Target VS '{target_name}' not found!")
            return None

        
        if target_vs.get('enabled') == True:
            logging.info(f"Validation Passed: {target_name} is enabled.")
            
            return target_vs
        else:
            logging.warning(f"Validation Failed: {target_name} is already disabled or status unknown.")
            return target_vs 

   
    def task_trigger(self, target_vs):
        logging.info("--- Stage 3: Task/Trigger ---")
        uuid = target_vs.get('uuid') 
        if not uuid:
            logging.error("Cannot proceed: UUID missing.")
            return

        url = f"{self.base_url}{self.config['api']['endpoints']['virtual_service']}/{uuid}"
        
      
        payload = {"enabled": False}
        
        response = self.session.put(url, json=payload)
        
        if response.status_code == 200:
            logging.info(f"PUT Request sent to disable VS (UUID: {uuid}).")
        else:
            logging.error(f"Failed to disable VS. Status: {response.status_code}")

    
    def post_validation(self, target_vs):
        logging.info("--- Stage 4: Post-Validation ---")
        uuid = target_vs.get('uuid')
        url = f"{self.base_url}{self.config['api']['endpoints']['virtual_service']}/{uuid}"
        
        response = self.session.get(url)
        if response.status_code == 200:
            data = response.json()
            if data.get('enabled') == False:
                logging.info("SUCCESS: Virtual Service is confirmed disabled.")
            else:
                logging.error("FAILURE: Virtual Service is still enabled.")
        else:
            logging.error("Failed to perform post-validation fetch.")

   
    def run_test(self):
       
        self.mock_ssh()
        self.mock_rdp()
        
        self.authenticate()
        
      
        vs_list = self.pre_fetcher()
        target_vs = self.pre_validation(vs_list)
        
        if target_vs:
            self.task_trigger(target_vs)
            
            time.sleep(1) 
            self.post_validation(target_vs)


def run_single_instance(test_id):
    logging.info(f"Starting Test Thread #{test_id}")
    config = load_config()
    framework = AviTestFramework(config)
    try:
        framework.run_test()
    except Exception as e:
        logging.error(f"Thread #{test_id} failed: {e}")
    logging.info(f"Finished Test Thread #{test_id}")

if __name__ == "__main__":
    logging.info("Initializing Test Framework...")
    config = load_config()
    num_threads = config['test_data']['parallel_execution_count']
    
  
    with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as executor:
        executor.map(run_single_instance, range(num_threads))