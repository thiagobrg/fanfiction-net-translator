# 📖 FanFic Tradutor Expert

Script Python que baixa fanfics do **fanfiction.net**, traduz para **Português Brasileiro** usando **GPT-4o** com glossário oficial de termos de Harry Potter, e gera arquivos **PDF**, **EPUB** e **Audiobook (MP3)** prontos para leitura.

---

## ✨ Funcionalidades

- 🕷️ **Scraper** — baixa todos os capítulos automaticamente do fanfiction.net
- 🤖 **Tradução por IA** — GPT-4o com glossário de +219 termos oficiais HP PT-BR (personagens, feitiços, lugares, criaturas, objetos mágicos)
- 💾 **Cache inteligente** — parágrafos já traduzidos são reutilizados; re-executar o script é seguro e econômico
- 📄 **PDF** — formato A5, capa, sumário, texto justificado, paleta temática (azul escuro + dourado)
- 📱 **EPUB** — compatível com Calibre, Kindle e Kobo
- 🎧 **Audiobook** — um MP3 por capítulo via OpenAI TTS (voz configurável)
- ⚠️ **Alerta de custo** — estima o custo em USD antes de qualquer operação paga (tradução e audiobook)

---

## ⚙️ Pré-requisitos

| Requisito | Versão mínima |
|---|---|
| Python | 3.10+ |
| Conta OpenAI com API Key | — |
| ffmpeg *(opcional)* | qualquer versão |

> **ffmpeg** é opcional — usado para melhor qualidade na concatenação dos MP3 do audiobook. Sem ele, a concatenação binária simples ainda funciona na maioria dos players.  
> Download: https://ffmpeg.org/download.html (adicione ao PATH)

---

## 📦 Instalação

```bash
# Clone o repositório
git clone https://github.com/seu-usuario/fanfic-tradutor-expert
cd fanfic-tradutor-expert

# Crie um ambiente virtual (recomendado)
python -m venv .venv

# Ative o ambiente virtual
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Instale as dependências
pip install openai cloudscraper beautifulsoup4 lxml reportlab ebooklib Pillow tenacity
```

---

## 🔑 API Key da OpenAI

Defina a variável de ambiente para não precisar digitar a key a cada execução:

```bash
# Windows (PowerShell)
$env:OPENAI_API_KEY = "sk-..."

# Windows (CMD)
set OPENAI_API_KEY=sk-...

# Linux/macOS
export OPENAI_API_KEY="sk-..."
```

Obtenha sua API Key em: https://platform.openai.com/api-keys

---

## 🚀 Como usar

```bash
python fanfic_tradutor_expert.py
```

O script exibe um menu interativo que guia cada etapa:

```
╔══════════════════════════════════════════════════════════════╗
║           ✦  FanFic Tradutor Expert  ✦                       ║
║  Scrape · Tradução GPT-4o · PDF · EPUB · Audiobook           ║
╚══════════════════════════════════════════════════════════════╝

URL ou Story ID do fanfiction.net: https://www.fanfiction.net/s/5521420
API Key: (lida de OPENAI_API_KEY ou solicitada com entrada oculta)
Diretório de saída [Desktop atual]:

O que deseja executar?
1. Scrape (baixar capítulos do site)? [S/n]
2. Traduzir com GPT-4o? [S/n]
3. Gerar PDF? [S/n]
4. Gerar EPUB? [S/n]
5. Gerar Audiobook (tem custo adicional)? [s/N]
```

### Exemplo com Story ID direto

A URL `https://www.fanfiction.net/s/5521420/1/Aurors-and-Schoolgirls` tem Story ID `5521420`.  
Você pode colar a URL completa ou apenas o número.

---

## 📁 Arquivos gerados

| Arquivo | Descrição |
|---|---|
| `fanfic_{id}_raw.json` | Capítulos originais em inglês |
| `fanfic_{id}_pt.json` | Capítulos traduzidos em PT-BR |
| `traducao_cache.json` | Cache de traduções (reutilizado em execuções futuras) |
| `{Titulo}_PT.pdf` | Livro em PDF formato A5 |
| `{Titulo}_PT.epub` | Livro em EPUB para e-readers |
| `audiobook_{id}/` | Pasta com um MP3 por capítulo |

---

## 💰 Estimativa de custos (OpenAI)

O script exibe estimativas antes de qualquer operação paga:

```
⚠️  Estimativa de custo da TRADUÇÃO:
   Tokens estimados (in+out): ~45.000
   Custo estimado:            ~USD $0.34
   (GPT-4o: $2.50/1M input · $10.00/1M output)

⚠️  Estimativa de custo do AUDIOBOOK:
   Total de caracteres: ~180.000
   Custo estimado:      ~USD $2.70
   (TTS-1: $15.00 / 1M caracteres)
```

Referência para uma fic de 15–20 capítulos:
- **Tradução**: ~$0.30–2.00 dependendo do tamanho
- **Audiobook**: ~$2–10 dependendo do tamanho

---

## 📚 Glossário HP PT-BR integrado

O system prompt do GPT-4o inclui os termos oficiais das traduções brasileiras:

| Inglês | Português |
|---|---|
| Gryffindor | Grifinória |
| Slytherin | Sonserina |
| Death Eaters | Comensais da Morte |
| Elder Wand | Varinha das Varinhas |
| Quidditch | Quadribol |
| Dementors | Dementadores |
| Ministry of Magic | Ministério da Magia |
| Ron Weasley | Rony Weasley |
| Ginny | Gina |
| ... | +200 termos |

---

## 🗂️ Estrutura do projeto

```
fanfic_tradutor_expert.py   # Script principal (único arquivo)
README.md
```

---

## 📋 Dependências

```
openai          # Tradução GPT-4o + TTS audiobook
cloudscraper    # Scraping com bypass anti-bot
beautifulsoup4  # Parser HTML
lxml            # Parser HTML robusto (evita bugs com <option>)
reportlab       # Geração de PDF
ebooklib        # Geração de EPUB
Pillow          # Processamento de imagem (dependência interna)
tenacity        # Retry automático para erros de rate limit
```

---

## ⚠️ Avisos

- Use com responsabilidade. Respeite os termos de uso do fanfiction.net e os direitos dos autores das fics.
- O script adiciona delays entre requisições para não sobrecarregar o servidor.
- Fanfics com muitos capítulos podem demorar vários minutos para traduzir (o cache evita retrabalho).

---

## 📄 Licença

MIT
