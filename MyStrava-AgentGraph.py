import os
import requests
from neo4j import GraphDatabase
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

# --- KONFIGURASI ---
client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"), 
    auth=(os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
)

# 1. FUNGSI INGESTION: PINDAHKAN DATA KE GRAPH
def ingest_data_to_graph(activities):
    with driver.session() as session:
        # Buat Node User & Profil
        session.run("""
            MERGE (u:User {name: 'Rahimon'})
            SET u.age = $age, u.smoking = $smoking, u.sleep = $sleep, u.target = $target
        """, age=os.getenv("USER_AGE"), smoking=os.getenv("USER_SMOKING"), 
             sleep=os.getenv("USER_SLEEP"), target=os.getenv("USER_TARGET"))

        # Buat Node Activities
        for run in activities:
            if run['type'] == 'Run':
                dist_km = run['distance'] / 1000
                pace_dec = (run['moving_time'] / 60) / dist_km
                
                query = """
                MATCH (u:User {name: 'Rahimon'})
                MERGE (a:Activity {id: $id})
                SET a.name = $name, a.distance = $dist, a.pace = $pace, a.date = datetime($date)
                MERGE (u)-[:PERFORMED]->(a)
                """
                session.run(query, id=run['id'], name=run['name'], 
                            dist=round(dist_km, 2), pace=round(pace_dec, 2), 
                            date=run['start_date_local'])
    return "Neo4j Graph Updated!"

# 2. FUNGSI ANALISIS GRAPH (KNOWLEDGE GRAPH POWERED)
def ask_coach_graph(question):
    # ringkasan fakta dari Graph untuk dijadikan konteks Claude
    with driver.session() as session:
        res = session.run("""
            MATCH (a:Activity)
            RETURN count(a) as total, avg(a.pace) as avg_p, max(a.distance) as max_d, min(a.pace) as best_p
        """).single()
        
        graph_context = f"""
        FAKTA DARI KNOWLEDGE GRAPH:
        - Total Lari Tercatat: {res['total']} kali
        - Rata-rata Pace: {round(res['avg_p'], 2)}
        - Jarak Terjauh: {res['max_d']} km
        - Pace Terbaik (PB): {res['best_p']}
        """

    system_prompt = f"""
    Kamu adalah Coach Lari Elite untuk target Pace {os.getenv('USER_TARGET')}.
    Gunakan data profil dan data dari Knowledge Graph berikut untuk menjawab.
    
    PROFIL ATLET:
    - Usia: {os.getenv('USER_AGE')} thn, TB/BB: {os.getenv('USER_HEIGHT')}/{os.getenv('USER_WEIGHT')}
    - Kebiasaan: {os.getenv('USER_SMOKING')}, Tidur: {os.getenv('USER_SLEEP')} jam
    - Pola Makan: {os.getenv('USER_DIET')}
    
    {graph_context}
    
    TUGASMU:
    1. Prediksi waktu mencapai target.
    2. Pola latihan dari historical data.
    3. Analisis dampak rokok/tidur.
    4. 3 perubahan konkret 30 hari ke depan.
    5. Motivasi tegas.
    """

    response = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=2000,
        temperature=0.7,
        messages=[{"role": "user", "content": system_prompt}]
    )
    return response.content[0].text

# 3. REFRESH TOKEN & AMBIL DATA STRAVA
def get_fresh_access_token():
    print("Mencoba menukar Refresh Token...")
    url = "https://www.strava.com/oauth/token"
    payload = {
        'client_id': os.getenv('STRAVA_CLIENT_ID'),
        'client_secret': os.getenv('STRAVA_CLIENT_SECRET'),
        'refresh_token': os.getenv('STRAVA_REFRESH_TOKEN'),
        'grant_type': 'refresh_token'
    }
    
    response = requests.post(url, data=payload)
    print(f"Status Code Refresh: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("Berhasil mendapatkan Access Token baru!")
        return data['access_token']
    else:
        # Ini akan memaksa pesan error muncul di terminal kamu
        print(f"GAGAL REFRESH: {response.text}")
        return None

# 4. AMBIL AKTIVITAS TERBARU DARI STRAVA

def get_latest_activities(limit=15):
    token = get_fresh_access_token()
    if not token:
        print("Berhenti: Tidak ada token untuk mengambil aktivitas.")
        return None

    url = "https://www.strava.com/api/v3/athlete/activities"
    headers = {'Authorization': f'Bearer {token}'}
    
    print(f"Meminta {limit} aktivitas terakhir...")
    response = requests.get(url, headers=headers, params={'per_page': limit})
    
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Gagal ambil aktivitas. Status: {response.status_code}")
        print(f"Pesan Strava: {response.text}")
        return None

# 5. RUN COACH GRAPH DENGAN DATA STRAVA TERBARU
activities = get_latest_activities()
ingest_data_to_graph(activities)
print(ask_coach_graph("Coach, lihat data saya di graph. Apa analisisnya?"))