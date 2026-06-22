import os
import time
import uuid
import base64
import shutil
import zipfile
import keyring
import requests
from pathlib import Path
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / "config.env")

USUARIO           = os.environ["DELI_USUARIO"]
PASTA_BASE        = os.environ["PASTA_BASE"]
CLUSTER_ID        = os.environ.get("CLUSTER_ID", "4")
PAYMENT_METHOD_ID = os.environ.get("PAYMENT_METHOD_ID", "1")

SENHA = keyring.get_password("deli", USUARIO)
if not SENHA:
    raise RuntimeError(
        f"Senha não encontrada no keyring para '{USUARIO}'.\n"
        "Cadastre com:\n"
        f"  python -c \"import keyring; keyring.set_password('deli', '{USUARIO}', 'SUA_SENHA')\""
    )

BRT = timezone(timedelta(hours=-3))

def calcular_periodo():
    data_inicio = os.environ.get("DATA_INICIO", "").strip()
    data_fim    = os.environ.get("DATA_FIM", "").strip()
    if data_inicio and data_fim:
        return (
            datetime.strptime(data_inicio, "%d/%m/%Y"),
            datetime.strptime(data_fim,    "%d/%m/%Y"),
        )
    hoje   = datetime.today()
    inicio = hoje - timedelta(days=hoje.weekday() + 7)
    fim    = inicio + timedelta(days=6)
    return inicio, fim

def preparar_pastas(inicio, fim):
    nome       = f"pdv_deli_relatorios_{inicio.strftime('%Y%m%d')}_{fim.strftime('%Y%m%d')}"
    pasta_raiz = os.path.join(PASTA_BASE, nome)

    if os.path.exists(pasta_raiz):
        itens = [i for i in os.listdir(pasta_raiz) if i != "old"]
        tem_arquivos = any(
            os.path.isfile(os.path.join(pasta_raiz, i)) or
            any(os.scandir(os.path.join(pasta_raiz, i)))
            for i in itens if os.path.exists(os.path.join(pasta_raiz, i))
        )
        if tem_arquivos:
            pasta_old = os.path.join(pasta_raiz, "old")
            if os.path.exists(pasta_old):
                shutil.rmtree(pasta_old)
            os.makedirs(pasta_old)
            for item in itens:
                shutil.move(os.path.join(pasta_raiz, item), os.path.join(pasta_old, item))

    pastas = {
        "vendas":   os.path.join(pasta_raiz, "vendas"),
        "gorjetas": os.path.join(pasta_raiz, "gorjetas"),
        "despesas": os.path.join(pasta_raiz, "despesas"),
    }
    for p in pastas.values():
        os.makedirs(p, exist_ok=True)

    return pastas

def fazer_login():
    print("Fazendo login...")
    resp = requests.post(
        "https://auth.fu.do/authenticate",
        json={"login": USUARIO, "password": SENHA},
        headers={
            "fudo-request-id": str(uuid.uuid4()),
            "origin": "https://app-v2.deli.com.br",
            "accept": "application/json",
        }
    )
    resp.raise_for_status()
    data  = resp.json()
    token = data.get("token") or data.get("access_token") or data.get("authToken")
    if not token:
        raise ValueError(f"Token não encontrado. Campos retornados: {list(data.keys())}")
    print("Login realizado com sucesso.")
    return token

def headers_api(token, origin="https://app-v2.deli.com.br"):
    return {
        "Authorization":   f"Bearer {token}",
        "fudo-cluster-id": CLUSTER_ID,
        "fudo-request-id": str(uuid.uuid4()),
        "origin":          origin,
        "accept":          "application/json, text/plain, */*",
    }

def utc_iso(data, fim_dia=False):
    hora = 23 if fim_dia else 0
    minu = 59 if fim_dia else 0
    dt   = datetime(data.year, data.month, data.day, hora, minu, tzinfo=BRT)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def decodificar_resposta(resp):
    conteudo     = resp.content
    content_type = resp.headers.get("content-type", "")
    if "json" in content_type or conteudo[:1] == b"{":
        campo = resp.json().get("data")
        if isinstance(campo, str):
            conteudo = base64.b64decode(campo)
    return conteudo

def salvar_resposta(conteudo, caminho):
    if conteudo[:2] == b"PK":
        caminho = os.path.splitext(caminho)[0] + ".zip"
    with open(caminho, "wb") as f:
        f.write(conteudo)
    if caminho.endswith(".zip"):
        pasta = os.path.dirname(caminho)
        with zipfile.ZipFile(caminho, "r") as z:
            z.extractall(pasta)
        os.remove(caminho)
        caminho = pasta
    return caminho

def salvar_stream(url, caminho, headers=None):
    resp = requests.get(url, headers=headers)
    resp.raise_for_status()
    return salvar_resposta(decodificar_resposta(resp), caminho)

def exportar_vendas(token, inicio, fim, pasta):
    print("Exportando Vendas...")
    url = (
        f"https://api.fu.do/sales.xls"
        f"?dateType=r&dc=0"
        f"&t1={utc_iso(inicio)}"
        f"&t2={utc_iso(fim, fim_dia=True)}"
    )
    caminho = salvar_stream(url, os.path.join(pasta, "vendas.xls"), headers_api(token))
    print(f"✔ Vendas salvo: {caminho}")

def exportar_gorjetas(token, inicio, fim, pasta):
    print("Exportando Gorjetas...")
    url = (
        f"https://api.fu.do/tips.xls"
        f"?dateType=r&dc=0"
        f"&t1={utc_iso(inicio)}"
        f"&t2={utc_iso(fim, fim_dia=True)}"
    )
    caminho = salvar_stream(url, os.path.join(pasta, "gorjetas.xls"), headers_api(token))
    print(f"✔ Gorjetas salvo: {caminho}")

def exportar_despesas(token, inicio, fim, pasta):
    print("Exportando Despesas...")

    t1 = utc_iso(inicio)
    t2 = utc_iso(fim, fim_dia=True)
    h  = {**headers_api(token, origin="https://app.deli.com.br"), "content-type": "application/json"}

    body = {
        "data": {
            "type": "ExpensesExport",
            "attributes": {
                "filter": {
                    "createdAt": f"and(gte.{t1},lte.{t2})",
                    "payments": {
                        "paymentMethodId": f"eq.{PAYMENT_METHOD_ID}",
                        "canceled": "neq.true",
                    }
                }
            }
        }
    }

    resp = requests.post("https://api.fu.do/v1alpha1/expenses-exports", json=body, headers=h)
    if not resp.ok:
        raise RuntimeError(f"Erro ao criar job ({resp.status_code}): {resp.text}")
    job_id = resp.json()["data"]["id"]
    print(f"  Job criado: {job_id}")

    job_url = f"https://api.fu.do/v1alpha1/expenses-exports/jobs/{job_id}"
    for _ in range(60):
        time.sleep(3)
        resp = requests.get(job_url, headers={**h, "fudo-request-id": str(uuid.uuid4())})
        if not resp.ok:
            raise RuntimeError(f"Erro ao consultar job ({resp.status_code}): {resp.text}")

        content_type = resp.headers.get("content-type", "")
        if resp.content[:2] == b"PK" or "octet-stream" in content_type or "spreadsheet" in content_type:
            caminho = os.path.join(pasta, "despesas.xlsx")
            with open(caminho, "wb") as f:
                f.write(resp.content)
            print(f"✔ Despesas salvo: {caminho}")
            return

        if not resp.text.strip():
            print("  Aguardando job...")
            continue

        job    = resp.json()["data"]
        status = job["attributes"]["status"]
        print(f"  Status: {status}...")
        if status == "failed":
            raise RuntimeError(f"Job de despesas falhou: {job['attributes']}")

    raise TimeoutError("Job de despesas não concluído em 3 minutos.")

def main():
    inicio, fim = calcular_periodo()
    print(f"Período: {inicio.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')}")

    os.makedirs(PASTA_BASE, exist_ok=True)
    pastas = preparar_pastas(inicio, fim)
    token  = fazer_login()

    exportar_vendas(token, inicio, fim, pastas["vendas"])
    exportar_gorjetas(token, inicio, fim, pastas["gorjetas"])
    exportar_despesas(token, inicio, fim, pastas["despesas"])

    print("\n✅ Todos os relatórios exportados com sucesso!")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ Erro: {e}")
