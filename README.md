# 💬 Chatbot de Agendamento (Django, Evolution API & PostgreSQL)

![Status](https://img.shields.io/badge/status-concluído-green)
![Linguagem](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Framework](https://img.shields.io/badge/Django-092E20?style=for-the-badge&logo=django&logoColor=white)
![Database](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)
![Ambiente](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

Este é um projeto Python/Django que implementa um Chatbot de Agendamento de Serviços robusto, utilizando a **Evolution API** para comunicação via WhatsApp. O sistema é projetado para prestadores de serviço (como salões de beleza), focando na automação de agendamentos e no controle financeiro, tudo orquestrado por uma máquina de estados eficiente.

***

## 🏁 Sobre o Desafio

O objetivo principal é fornecer uma solução escalável e de baixo custo que permite aos prestadores de serviço:

-   **Gerenciar a Disponibilidade:** Automatizar a gestão de horários de profissionais e aceitar agendamentos diretamente pelo WhatsApp, 24 horas por dia.
-   **Controle Financeiro Integrado:** Utilizar um painel administrativo (Django Admin) para visualizar faturamento e gerir despesas (incluindo parcelamentos).
-   **Arquitetura Moderna:** Adotar uma stack tecnológica conteinerizada (Docker, Django, Redis, PostgreSQL) para um ambiente de desenvolvimento e produção padronizado e robusto.

***

## ✨ Funcionalidades

-   **Fluxo de Agendamento Completo:** Lógica passo a passo para o cliente (Serviço Principal → Variação → Data → Horário → Confirmação).
-   **Máquina de Estados Inteligente (Redis):** Gerenciamento do estado da conversa para cada cliente, permitindo que a interação seja retomada de onde parou.
-   **Gerenciamento de Horários:** Profissionais definem seus horários de trabalho e bloqueios (férias, folgas) via Django Admin.
-   **Base Financeira:** Modelos para rastrear receitas provenientes dos agendamentos e despesas gerais (com suporte a pagamentos parcelados).
-   **API para Mobile:** Uso do Django REST Framework para endpoints, facilitando a criação de um App Mobile complementar.

***

## 🛠️ Tecnologias Utilizadas

| Categoria     | Tecnologia              | Função                                               |
|---------------|-------------------------|------------------------------------------------------|
| **Backend** | `Python 3`              | Linguagem de programação principal.                  |
|               | `Django`                | Framework para lógica de negócios e Admin.           |
|               | `Django REST Framework` | Criação de APIs REST.                                |
| **Infra** | `PostgreSQL`            | Banco de dados principal persistente.                |
|               | `Redis`                 | Banco de dados em memória para a Máquina de Estados. |
| **Comunicação**| `Evolution API`         | Gateway de comunicação para o WhatsApp.              |
| **Ambiente** | `Docker` e `WSL`        | Conteinerização e ambiente de desenvolvimento.       |

***

## 🚀 Guia de Inicialização (Primeiro Setup)

Certifique-se de ter o **Docker Desktop** (com integração WSL/Ubuntu) e o **Python 3** instalados na sua máquina.

### 1. Ativar o Ambiente e Infraestrutura

Execute esta sequência de comandos no terminal WSL (Ubuntu), na pasta raiz do projeto:

```bash
# 1. Ative o ambiente virtual
source venv-wsl/bin/activate

# 2. Inicie os contêineres (PostgreSQL, Redis, Evolution API)
docker-compose up -d

# 3. Garanta que as tabelas sejam criadas (aplique migrações)
python3 manage.py makemigrations agendamento
python3 manage.py migrate
```

### 2. Configurações Finais e Acesso

#### 2.1 Crie o Superusuário

Crie o usuário administrador para acessar o painel:
```bash
python3 manage.py createsuperuser
# Exemplo de credenciais: Login: admin | Senha: lago20am
```

#### 2.2 Inicie o Servidor Django
```bash
python3 manage.py runserver
```

#### 2.3 Configure o Webhook da Evolution API

Acesse o Painel Evolution (`http://localhost:8080/manager/`) para conectar sua instância do WhatsApp (escaneando o QR Code). Em seguida, configure o **Webhook URL** para:
```
[http://host.docker.internal:8000/api/webhook/SalaoDeSandra/](http://host.docker.internal:8000/api/webhook/SalaoDeSandra/)
```

***

## 🔗 URLs de Acesso Rápido

| Painel             | Função                            | URL                                  |
|--------------------|-----------------------------------|--------------------------------------|
| **Django Admin** | Gerenciamento de Dados e Cadastros| `http://127.0.0.1:8000/admin/`       |
| **Evolution Manager**| Gestão de Instâncias WhatsApp     | `http://localhost:8080/manager/`     |
| **Teste do Chatbot**| Ponto de Teste                    | Envie "agendar" para o número conectado.|

***

## ⚠️ Dica de Manutenção

Se um cliente travar no meio do fluxo, você pode limpar o estado dele no Redis para permitir que ele recomece a conversa:

```bash
# 1. Acesse o CLI do Redis dentro do contêiner
docker exec -it redis redis-cli

# 2. Delete a chave do cliente (substitua pelo número correto)
DEL 557399785693

# 3. Saia do CLI
exit
```
