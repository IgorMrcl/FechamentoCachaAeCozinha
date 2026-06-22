# ExportReportDeli

Script Python que baixa automaticamente os relatórios semanais de **Vendas**, **Gorjetas** e **Despesas** da plataforma Deli, organizando-os em pastas por período.

## Estrutura gerada

```
C:
└── pdv_deli_relatorios__AAAAMMDD_AAAAMMDD
    ├── vendas
    │   └── vendas.xls
    ├── gorjetas
    │   └── gorjetas.xls
    └── despesas
        └── despesas.xlsx
```

Em caso de reprocessamento, o conteúdo anterior é movido para uma subpasta `old/` antes de uma nova exportação. Caso ocorra outro reprocessamento os arquivos da primeira execução são excluidos permanentemente.

---

## Pré-requisitos

### 1. Python

**Windows**
Baixe o instalador em https://www.python.org/downloads/ e marque a opção **"Add Python to PATH"** durante a instalação.

**macOS**
```bash
brew install python
```

**Linux (Debian/Ubuntu)**
```bash
sudo apt update && sudo apt install python3 python3-pip
```

Verifique a instalação:
```bash
python --version
```

---

### 2. Bibliotecas

```bash
pip install requests python-dotenv keyring
```

> **Linux:** o keyring exige um backend instalado. Instale também:
> ```bash
> pip install keyrings.alt
> # ou, se usar GNOME:
> sudo apt install gnome-keyring python3-secretstorage
> ```

---

## Configuração

### 1. Edite o arquivo `config.env`

```env
DELI_USUARIO=seu@email.com
PASTA_BASE=C:\Users\voce\Desktop\aeFC   # Windows
# PASTA_BASE=/Users/voce/Desktop/aeFC   # macOS / Linux

CLUSTER_ID=4
PAYMENT_METHOD_ID=1
```

### 2. Cadastre a senha no armazenamento seguro do sistema

Execute **uma única vez** no terminal. Substitua `seu@email.com` e `sua_senha` pelos valores reais.

**Windows (PowerShell)**
```powershell
python -c "import keyring; keyring.set_password('deli', 'seu@email.com', 'sua_senha')"
```

**macOS**
```bash
python3 -c "import keyring; keyring.set_password('deli', 'seu@email.com', 'sua_senha')"
```

**Linux**
```bash
python3 -c "import keyring; keyring.set_password('deli', 'seu@email.com', 'sua_senha')"
```

A senha é armazenada de forma criptografada pelo próprio sistema operacional:
- **Windows** → Credential Manager (DPAPI)
- **macOS** → Keychain (AES-256)
- **Linux** → GNOME Keyring / KWallet

Nenhuma senha fica gravada em texto legível em disco.

---

## Execução

```bash
python ExportReportDeli.py
```

O script calcula automaticamente o intervalo da semana anterior (segunda a domingo) e exporta os três relatórios.

---

## Solução de problemas

**"Senha não encontrada no keyring"**
Execute o comando de cadastro da seção acima com o mesmo usuário configurado em `config.env`.

**"DELI_USUARIO não definido"**
Verifique se o arquivo `config.env` está na mesma pasta que o script e se o campo está preenchido.
