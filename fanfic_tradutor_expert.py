# -*- coding: utf-8 -*-
"""
FanFic Tradutor Expert
======================
Scraper + Tradução (GPT-4o) + PDF + EPUB + Audiobook
Focado em fanfics do fanfiction.net com glossário oficial Harry Potter PT-BR.

Dependências:
    pip install openai cloudscraper beautifulsoup4 reportlab ebooklib Pillow tenacity
    (audiobook: recomenda-se ffmpeg instalado e no PATH para concatenação de alta qualidade)
"""

from __future__ import annotations

import getpass
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 1 — CONSTANTES E GLOSSÁRIO OFICIAL HP
# ═══════════════════════════════════════════════════════════════════════════════

# Modelo e preços (USD por 1M tokens / 1M chars)
OPENAI_MODEL        = "gpt-4o"
PRICE_INPUT_PER_1M  = 2.50   # USD — input tokens
PRICE_OUTPUT_PER_1M = 10.00  # USD — output tokens
PRICE_TTS_PER_1M    = 15.00  # USD — caracteres TTS-1

MAX_PARAGRAPHS_PER_BATCH = 8   # parágrafos por chamada ao GPT
TTS_CHUNK_SIZE           = 4000  # chars máximos por requisição TTS

# Glossário oficial Harry Potter PT-BR → injetado no system prompt como lei
GLOSSARIO_HP: dict[str, str] = {
    # ── Personagens ────────────────────────────────────────────────────────
    "Harry Potter": "Harry Potter",
    "Hermione Granger": "Hermione Granger",
    "Ron Weasley": "Rony Weasley",
    "Ronald Weasley": "Rony Weasley",
    "Ronald": "Rony",
    "Ron": "Rony",
    "Ginny Weasley": "Gina Weasley",
    "Ginny": "Gina",
    "George Weasley": "Jorge Weasley",
    "George": "Jorge",
    "Fred Weasley": "Frederico Weasley",
    "Fred": "Frederico",
    "Bill Weasley": "Gui Weasley",
    "Bill": "Gui",
    "Charlie Weasley": "Carlos Weasley",
    "Charlie": "Carlos",
    "Percy Weasley": "Percy Weasley",
    "Arthur Weasley": "Artur Weasley",
    "Molly Weasley": "Molly Weasley",
    "Albus Dumbledore": "Alvo Dumbledore",
    "Albus": "Alvo",
    "Severus Snape": "Severo Snape",
    "Severus": "Severo",
    "Remus Lupin": "Remo Lupin",
    "Remus": "Remo",
    "Nymphadora Tonks": "Ninfa Tonks",
    "Tonks": "Tonks",
    "Sirius Black": "Sirius Black",
    "Sirius": "Sirius",
    "Bellatrix Lestrange": "Belatriz Lestrange",
    "Bellatrix": "Belatriz",
    "Voldemort": "Voldemort",
    "Tom Riddle": "Tom Riddle",
    "Tom": "Tom",
    "Draco Malfoy": "Dráco Malfoy",
    "Draco": "Dráco",
    "Lucius Malfoy": "Lúcius Malfoy",
    "Lucius": "Lúcius",
    "Narcissa Malfoy": "Narcisa Malfoy",
    "Narcissa": "Narcisa",
    "Neville Longbottom": "Neville Longbottom",
    "Neville": "Neville",
    "Luna Lovegood": "Luna Lovegood",
    "Luna": "Luna",
    "Dean Thomas": "Dino Thomas",
    "Dean": "Dino",
    "Seamus Finnigan": "Seamus Finnigan",
    "Lavender Brown": "Lilá Brown",
    "Lavender": "Lilá",
    "Parvati Patil": "Párvati Patil",
    "Viktor Krum": "Vítor Krum",
    "Viktor": "Vítor",
    "Fleur Delacour": "Fleur Delacour",
    "Cedric Diggory": "Cedrico Diggory",
    "Cedric": "Cedrico",
    "Dobby": "Dobby",
    "Kreacher": "Monstro",
    "Fawkes": "Fênix",
    "Hedwig": "Edwiges",
    "Norbert": "Norbert",
    # ── Casas ──────────────────────────────────────────────────────────────
    "Gryffindor": "Grifinória",
    "Slytherin": "Sonserina",
    "Hufflepuff": "Lufa-Lufa",
    "Ravenclaw": "Corvinal",
    # ── Lugares ────────────────────────────────────────────────────────────
    "Hogwarts": "Hogwarts",
    "Hogwarts School of Witchcraft and Wizardry": "Escola de Magia e Bruxaria de Hogwarts",
    "Diagon Alley": "Beco Diagonal",
    "Knockturn Alley": "Beco Borgin",
    "Hogsmeade": "Hogsmeade",
    "The Burrow": "A Toca",
    "the Burrow": "a Toca",
    "Grimmauld Place": "Largo Grimmauld",
    "Number 12, Grimmauld Place": "Número 12, Largo Grimmauld",
    "Azkaban": "Azkaban",
    "Godric's Hollow": "Vale dos Godric",
    "Spinner's End": "Beco dos Tecelões",
    "Forbidden Forest": "Floresta Proibida",
    "the forbidden forest": "a Floresta Proibida",
    "Chamber of Secrets": "Câmara Secreta",
    "Room of Requirement": "Sala Precisa",
    "the Room of Requirement": "a Sala Precisa",
    "Great Hall": "Salão Principal",
    "Ministry of Magic": "Ministério da Magia",
    "the Ministry": "o Ministério",
    "Gringotts": "Gringotes",
    "Platform Nine and Three-Quarters": "Plataforma Nove e Três Quartos",
    "King's Cross": "King's Cross",
    "Shrieking Shack": "Cabana Uivante",
    "Quidditch pitch": "campo de Quadribol",
    # ── Feitiços ───────────────────────────────────────────────────────────
    "Avada Kedavra": "Avada Kedavra",
    "Crucio": "Crucio",
    "Imperio": "Império",
    "Expelliarmus": "Expelliarmus",
    "Wingardium Leviosa": "Wingardium Leviosa",
    "Alohomora": "Alohomora",
    "Expecto Patronum": "Expecto Patronum",
    "Lumos": "Lumos",
    "Nox": "Nox",
    "Accio": "Accio",
    "Stupefy": "Stupefy",
    "Protego": "Protego",
    "Petrificus Totalus": "Petrificus Totalus",
    "Obliviate": "Obliviate",
    "Sectumsempra": "Sectumsempra",
    "Aguamenti": "Aguamenti",
    "Reparo": "Reparo",
    "Riddikulus": "Riddikulus",
    "Legilimency": "Legilimência",
    "Legilimens": "Legilimens",
    "Occlumency": "Occlumência",
    "Occlumens": "Occlumens",
    "Veritaserum": "Veritaserum",
    # ── Objetos e termos mágicos ───────────────────────────────────────────
    "Horcrux": "Horcrux",
    "Horcruxes": "Horcruxes",
    "Elder Wand": "Varinha das Varinhas",
    "the Elder Wand": "a Varinha das Varinhas",
    "Resurrection Stone": "Pedra da Ressurreição",
    "Invisibility Cloak": "Capa da Invisibilidade",
    "Deathly Hallows": "Relíquias da Morte",
    "Marauder's Map": "Mapa do Maroto",
    "Pensieve": "Pensatório",
    "Patronus": "Patrono",
    "Animagus": "Animago",
    "Animagi": "Animagos",
    "Patronus charm": "feitiço do Patrono",
    "Polyjuice Potion": "Poção Polissuco",
    "Mandrake": "Mandrágora",
    "Mandrakes": "Mandrágoras",
    "Portkey": "Chave de Portal",
    "Portkeys": "Chaves de Portal",
    "Floo Powder": "Pó de Flu",
    "Floo Network": "Rede Flu",
    "Floo": "Flu",
    "Quidditch": "Quadribol",
    "Quaffle": "Quaffle",
    "Bludger": "Balaço",
    "Bludgers": "Balaços",
    "Golden Snitch": "Pomo de Ouro",
    "Snitch": "Pomo",
    "broomstick": "vassoura",
    "Firebolt": "Firebolt",
    "Nimbus": "Nimbus",
    "wand": "varinha",
    "wands": "varinhas",
    # ── Criaturas ──────────────────────────────────────────────────────────
    "house-elf": "elfo doméstico",
    "house-elves": "elfos domésticos",
    "hippogriff": "hipogrifo",
    "Hippogriff": "Hipogrifo",
    "Hippogriffs": "Hipogrifos",
    "Thestral": "Thestral",
    "Thestrals": "Thestrals",
    "Dementor": "Dementador",
    "Dementors": "Dementadores",
    "Basilisk": "Basilisco",
    "werewolf": "lobisomem",
    "werewolves": "lobisomens",
    "Fenrir Greyback": "Fenrir Greyback",
    "phoenix": "fênix",
    "Phoenix": "Fênix",
    "acromantula": "acromantula",
    "Acromantula": "Acromantula",
    "giant": "gigante",
    "centaur": "centauro",
    "centaurs": "centauros",
    "goblin": "goblin",
    "goblins": "goblins",
    "troll": "troll",
    "trolls": "trolls",
    # ── Organizações / grupos ──────────────────────────────────────────────
    "Death Eater": "Comensal da Morte",
    "Death Eaters": "Comensais da Morte",
    "Order of the Phoenix": "Ordem da Fênix",
    "the Order": "a Ordem",
    "Dumbledore's Army": "Exército de Dumbledore",
    "the DA": "o ED",
    "Auror": "Auror",
    "Aurors": "Aurores",
    "Muggle": "Trouxa",
    "Muggles": "Trouxas",
    "muggle": "trouxa",
    "muggle-born": "nascido-trouxa",
    "Muggle-born": "Nascido-Trouxa",
    "Mudblood": "Sangue-Ruim",
    "half-blood": "mestiço",
    "Half-blood": "Mestiço",
    "pure-blood": "sangue-puro",
    "Pure-blood": "Sangue-Puro",
    "Apparate": "Aparatar",
    "Apparated": "Aparatou",
    "Apparating": "Aparatando",
    "Apparition": "Aparatação",
    "Disapparate": "Desaparatar",
    "Disapparated": "Desaparatou",
    # ── Termos gerais do mundo mágico ──────────────────────────────────────
    "Chocolate Frog": "Sapo de Chocolate",
    "Chocolate Frogs": "Sapos de Chocolate",
    "Every-Flavor Beans": "Jujubas de Todos os Sabores",
    "butterbeer": "cerveja amanteigada",
    "Butterbeer": "Cerveja Amanteigada",
    "Daily Prophet": "Profeta Diário",
    "The Quibbler": "A Biruta",
    "St. Mungo's": "São Mungus",
    "Hogwarts Express": "Expresso de Hogwarts",
    "O.W.L.": "B.U.F.O.",
    "O.W.L.s": "B.U.F.O.s",
    "N.E.W.T.": "M.I.C.A.",
    "N.E.W.T.s": "M.I.C.A.s",
    "Transfiguration": "Transfiguração",
    "Divination": "Adivinhação",
    "Arithmancy": "Aritmância",
    "Astronomy": "Astronomia",
    "Charms": "Feitiços",
    "Defence Against the Dark Arts": "Defesa Contra as Artes das Trevas",
    "Defense Against the Dark Arts": "Defesa Contra as Artes das Trevas",
    "Dark Arts": "Artes das Trevas",
    "Care of Magical Creatures": "Trato das Criaturas Mágicas",
    "Potions": "Poções",
    "Herbology": "Herbologia",
    "History of Magic": "História da Magia",
    "Headmaster": "Diretor",
    "Headmistress": "Diretora",
}

# Formatação do glossário para o system prompt
def _formatar_glossario() -> str:
    linhas = ["GLOSSÁRIO OFICIAL (use EXATAMENTE estes termos, nunca os altere):"]
    for en, pt in GLOSSARIO_HP.items():
        if en != pt:
            linhas.append(f"  • {en!r} → {pt!r}")
    return "\n".join(linhas)


SYSTEM_PROMPT_TRADUCAO = f"""Você é um tradutor literário especialista em fanfictions de Harry Potter para o Português Brasileiro.

REGRAS OBRIGATÓRIAS:
1. Traduza o texto de forma natural, fluida e literária — como uma tradução editorial de qualidade.
2. Preserve o estilo e tom do autor (dramático, humorístico, introspectivo, etc.).
3. NÃO traduza nomes próprios de personagens, lugares e feitiços que não estejam no glossário.
4. Aplique RIGOROSAMENTE o glossário abaixo — qualquer desvio é um erro grave.
5. Preserve pontuação, quebras de parágrafo e formatação do original.
6. Você receberá um JSON array de strings (parágrafos) e deve retornar um JSON array de strings traduzidas, na MESMA ORDEM e com o MESMO número de elementos.
7. Retorne APENAS o JSON array, sem texto extra, sem markdown, sem explicações.

{_formatar_glossario()}
"""


# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 2 — SCRAPER
# ═══════════════════════════════════════════════════════════════════════════════

class FanFicScraper:
    """Baixa todos os capítulos de uma fic do fanfiction.net."""

    BASE = "https://www.fanfiction.net/s/{story_id}"

    def __init__(self, story_id: str):
        self.story_id = story_id
        self.base_url = self.BASE.format(story_id=story_id)
        try:
            import cloudscraper
        except ImportError:
            _abort("cloudscraper não instalado. Execute: pip install cloudscraper")
        self._scraper = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "mobile": False}
        )

    @staticmethod
    def extract_story_id(url_or_id: str) -> str:
        """Extrai o story ID de uma URL ou devolve o ID diretamente."""
        m = re.search(r"fanfiction\.net/s/(\d+)", url_or_id)
        if m:
            return m.group(1)
        if url_or_id.strip().isdigit():
            return url_or_id.strip()
        _abort(f"Não foi possível extrair um story ID de: {url_or_id!r}")

    def fetch_chapter(self, chapter_num: int) -> str | None:
        url = f"{self.base_url}/{chapter_num}/"
        for attempt in range(3):
            try:
                r = self._scraper.get(url, timeout=30)
                r.raise_for_status()
                return r.text
            except Exception as e:
                print(f"  [AVISO] Tentativa {attempt+1}/3 falhou para cap {chapter_num}: {e}")
                time.sleep(2 ** attempt)
        print(f"  [ERRO] Falha ao baixar capítulo {chapter_num}.")
        return None

    def parse_chapter(self, html: str):
        from bs4 import BeautifulSoup
        # Use lxml parser: html.parser does not implicitly close <option> tags,
        # causing get_text() on the selected option to include ALL subsequent options.
        try:
            soup = BeautifulSoup(html, "lxml")
        except Exception:
            soup = BeautifulSoup(html, "html.parser")

        story_title = ""
        title_tag = soup.find("b", class_="xcontrast_txt")
        if title_tag:
            story_title = title_tag.get_text(strip=True)

        total_chapters = 1
        select = soup.find("select", id="chap_select")
        if select:
            options = select.find_all("option")
            total_chapters = len(options)

        chapter_title = ""
        if select:
            selected = select.find("option", selected=True)
            if selected:
                chapter_title = re.sub(r"^\d+\.\s*", "", selected.get_text(strip=True))

        storytext = (
            soup.find("div", id="storytextp")
            or soup.find("div", class_="storytextp")
            or soup.find("div", {"role": "main"})
        )
        paragraphs = []
        if storytext:
            for p in storytext.find_all("p"):
                txt = p.get_text(separator=" ").strip()
                if txt:
                    paragraphs.append(txt)

        return story_title, total_chapters, chapter_title, paragraphs

    def scrape_all(self) -> dict:
        print("\n[SCRAPER] Baixando capítulo 1 para detectar metadados...")
        html1 = self.fetch_chapter(1)
        if not html1:
            _abort("Não foi possível baixar o primeiro capítulo.")

        story_title, total_chapters, ch1_title, ch1_paragraphs = self.parse_chapter(html1)
        print(f"  Título  : {story_title}")
        print(f"  Capítulos: {total_chapters}")

        data = {
            "title": story_title,
            "story_id": self.story_id,
            "total": total_chapters,
            "chapters": [{"title": ch1_title, "paragraphs": ch1_paragraphs}],
        }
        print(f"  Cap  1: '{ch1_title}' — {len(ch1_paragraphs)} parágrafos")

        for i in range(2, total_chapters + 1):
            time.sleep(1.5)
            html = self.fetch_chapter(i)
            if html:
                _, _, ch_title, paragraphs = self.parse_chapter(html)
                data["chapters"].append({"title": ch_title, "paragraphs": paragraphs})
                print(f"  Cap {i:2d}: '{ch_title}' — {len(paragraphs)} parágrafos")
            else:
                data["chapters"].append({"title": f"Capítulo {i}", "paragraphs": []})

        return data

    def save_json(self, data: dict, path: str):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"  Dados salvos em: {path}")


# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 3 — TRADUTOR GPT-4o
# ═══════════════════════════════════════════════════════════════════════════════

class _TranslationCache:
    """Cache thread-safe em JSON."""

    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        self.data: dict[str, str] = {}
        self._dirty = 0
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        print(f"  Cache de tradução carregado: {len(self.data)} entradas")

    def get(self, key: str) -> str | None:
        with self._lock:
            return self.data.get(key)

    def set_many(self, pairs: list[tuple[str, str]]):
        with self._lock:
            for k, v in pairs:
                self.data[k] = v
            self._dirty += len(pairs)
            if self._dirty >= 100:
                self._flush()

    def flush(self):
        with self._lock:
            self._flush()

    def _flush(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        self._dirty = 0


class OpenAITranslator:
    """Traduz texto usando GPT-4o com glossário HP embutido."""

    def __init__(self, api_key: str, model: str = OPENAI_MODEL):
        try:
            from openai import OpenAI
        except ImportError:
            _abort("openai não instalado. Execute: pip install openai")
        self._client = __import__("openai").OpenAI(api_key=api_key)
        self.model = model

    def _call_api(self, batch: list[str]) -> list[str]:
        """Envia um batch de parágrafos ao GPT e retorna lista traduzida."""
        from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
        import openai

        @retry(
            retry=retry_if_exception_type((openai.RateLimitError, openai.APITimeoutError)),
            wait=wait_exponential(multiplier=1, min=4, max=60),
            stop=stop_after_attempt(6),
        )
        def _do_call():
            response = self._client.chat.completions.create(
                model=self.model,
                temperature=0.3,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT_TRADUCAO},
                    {"role": "user",   "content": json.dumps(batch, ensure_ascii=False)},
                ],
            )
            raw = response.choices[0].message.content.strip()
            # Remove possível markdown ```json ... ```
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            result = json.loads(raw)
            if not isinstance(result, list) or len(result) != len(batch):
                raise ValueError(f"Resposta inesperada do modelo: {raw[:200]}")
            return result

        return _do_call()

    def translate_chapter(
        self,
        chapter: dict,
        cache: _TranslationCache,
        cap_idx: int,
        total: int,
    ) -> dict:
        paragraphs = chapter.get("paragraphs", [])
        n = len(paragraphs)
        translated = list(paragraphs)  # cópia, preenchida abaixo

        # Identifica quais parágrafos ainda não estão em cache
        uncached_indices = []
        for i, p in enumerate(paragraphs):
            cached = cache.get(p)
            if cached is not None:
                translated[i] = cached
            else:
                uncached_indices.append(i)

        # Divide os índices sem cache em batches
        batches: list[list[int]] = []
        for start in range(0, len(uncached_indices), MAX_PARAGRAPHS_PER_BATCH):
            batches.append(uncached_indices[start:start + MAX_PARAGRAPHS_PER_BATCH])

        total_batches = len(batches)
        print(f"  CAP {cap_idx+1:02d}/{total} — '{chapter.get('title','')}'"
              f" | {n} parágrafos | {len(uncached_indices)} a traduzir"
              f" | {total_batches} lotes")

        for b_idx, batch_indices in enumerate(batches, 1):
            batch_texts = [paragraphs[i] for i in batch_indices]
            try:
                results = self._call_api(batch_texts)
                new_pairs = list(zip(batch_texts, results))
                cache.set_many(new_pairs)
                for idx, result in zip(batch_indices, results):
                    translated[idx] = result
                print(f"    Lote {b_idx:03d}/{total_batches} OK")
            except Exception as e:
                print(f"    [ERRO] Lote {b_idx}: {e} — mantendo texto original")

        cache.flush()
        return {
            "title": chapter.get("title", ""),
            "title_original": chapter.get("title", ""),
            "paragraphs": translated,
        }

    def translate_all(self, data: dict, cache: _TranslationCache) -> dict:
        chapters = data.get("chapters", [])
        total = len(chapters)
        translated_chapters = []
        for idx, cap in enumerate(chapters):
            translated_cap = self.translate_chapter(cap, cache, idx, total)
            # Tenta traduzir o título do capítulo também
            title_en = translated_cap["title"]
            if title_en:
                cached_title = cache.get(title_en)
                if cached_title:
                    translated_cap["title"] = cached_title
                else:
                    try:
                        result = self._call_api([title_en])
                        translated_cap["title"] = result[0]
                        cache.set_many([(title_en, result[0])])
                    except Exception:
                        pass  # mantém título original se falhar
            translated_chapters.append(translated_cap)
        return {**data, "chapters": translated_chapters}


# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 4 — GERADOR PDF (reportlab)
# ═══════════════════════════════════════════════════════════════════════════════

class PDFGenerator:
    """Gera PDF A5 formatado usando reportlab."""

    def generate(self, data: dict, output_path: str):
        try:
            from reportlab.lib.pagesizes import A5
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.units import cm
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, PageBreak, HRFlowable,
            )
            from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
            from reportlab.lib.colors import HexColor
        except ImportError:
            _abort("reportlab não instalado. Execute: pip install reportlab")

        COLOR_BG_DARK = HexColor("#1a1a2e")
        COLOR_GOLD    = HexColor("#c8a951")
        COLOR_TEXT    = HexColor("#1c1c1c")
        COLOR_MUTED   = HexColor("#6c757d")
        COLOR_DIVIDER = HexColor("#9a8c98")

        def style(**kw):
            return ParagraphStyle("_", **kw)

        s_sep = style(fontSize=14, leading=18, alignment=TA_CENTER,
                      textColor=COLOR_DIVIDER, spaceBefore=16, spaceAfter=16)
        s_deco = style(fontSize=22, leading=26, alignment=TA_CENTER,
                       textColor=COLOR_GOLD, spaceBefore=10, spaceAfter=10)
        s_capa_titulo = style(fontSize=28, leading=34, alignment=TA_CENTER,
                              textColor=COLOR_GOLD, fontName="Helvetica-Bold", spaceAfter=12)
        s_capa_sub_grande = style(fontSize=20, leading=24, alignment=TA_CENTER,
                                  textColor=HexColor("#e0e0e0"), fontName="Helvetica-Bold",
                                  spaceAfter=8)
        s_capa_sub = style(fontSize=14, leading=18, alignment=TA_CENTER,
                           textColor=HexColor("#c9ada7"), fontName="Helvetica-Oblique",
                           spaceAfter=8)
        s_capa_info = style(fontSize=10, leading=14, alignment=TA_CENTER,
                            textColor=HexColor("#aaaaaa"), fontName="Helvetica")
        s_fonte = style(fontSize=8, alignment=TA_CENTER, textColor=HexColor("#888888"),
                        fontName="Helvetica-Oblique")
        s_cap_num = style(fontSize=11, leading=14, alignment=TA_CENTER,
                          textColor=COLOR_MUTED, fontName="Helvetica-Oblique", spaceAfter=4)
        s_cap_titulo = style(fontSize=18, leading=22, alignment=TA_CENTER,
                             textColor=COLOR_BG_DARK, fontName="Helvetica-Bold",
                             spaceBefore=40, spaceAfter=6)
        s_body = style(fontSize=10.5, leading=15.5, alignment=TA_JUSTIFY,
                       firstLineIndent=18, spaceBefore=4, spaceAfter=4,
                       textColor=COLOR_TEXT, fontName="Helvetica")
        s_sumario_titulo = style(fontSize=14, leading=18, alignment=TA_CENTER,
                                 textColor=COLOR_BG_DARK, fontName="Helvetica-Bold",
                                 spaceBefore=20, spaceAfter=20)
        s_sumario_item = style(fontSize=10, leading=16, alignment=TA_LEFT,
                               textColor=COLOR_TEXT, fontName="Helvetica", leftIndent=20)

        title = data.get("title", "FanFic")
        story_id = data.get("story_id", "")
        chapters = data.get("chapters", [])
        total = len(chapters)

        doc = SimpleDocTemplate(
            output_path, pagesize=A5,
            rightMargin=1.8*cm, leftMargin=1.8*cm,
            topMargin=2.2*cm,   bottomMargin=2.2*cm,
            title=f"{title} — Traduzido PT-BR",
            author="fanfiction.net",
        )

        elems = []

        # ── Capa ────────────────────────────────────────────────────────────
        source_url = f"fanfiction.net/s/{story_id}" if story_id else "fanfiction.net"
        elems += [
            Spacer(1, 2.5*cm),
            Paragraph("✦ ✦ ✦", s_sep),
            Spacer(1, 0.8*cm),
            Paragraph("Harry Potter", s_capa_titulo),
            Spacer(1, 0.3*cm),
            Paragraph(self._escape(title), s_capa_sub_grande),
            Spacer(1, 1.2*cm),
            Paragraph("⚯", s_deco),
            Spacer(1, 1.2*cm),
            Paragraph(f"{total} Cap&iacute;tulos &bull; Tradu&ccedil;&atilde;o PT-BR", s_capa_info),
            Spacer(1, 0.4*cm),
            Paragraph(f"Fonte: {source_url}", s_fonte),
            Spacer(1, 0.8*cm),
            Paragraph("✦ ✦ ✦", s_sep),
            PageBreak(),
        ]

        # ── Sumário ─────────────────────────────────────────────────────────
        elems.append(Paragraph("Sum&aacute;rio", s_sumario_titulo))
        elems.append(HRFlowable(width="80%", thickness=1, color=COLOR_DIVIDER,
                                spaceAfter=12, spaceBefore=4))
        for i, cap in enumerate(chapters, 1):
            elems.append(Paragraph(
                f"{i:02d}.  {self._escape(cap.get('title', f'Capítulo {i}'))}",
                s_sumario_item,
            ))
        elems.append(PageBreak())

        # ── Capítulos ────────────────────────────────────────────────────────
        for i, cap in enumerate(chapters, 1):
            cap_title = cap.get("title") or f"Capítulo {i}"
            elems.append(Paragraph(f"Cap&iacute;tulo {i}", s_cap_num))
            elems.append(Paragraph(self._escape(cap_title), s_cap_titulo))
            elems.append(HRFlowable(width="60%", thickness=0.5, color=COLOR_DIVIDER,
                                    spaceAfter=20, spaceBefore=4))
            for para in cap.get("paragraphs", []):
                para = para.strip()
                if not para:
                    continue
                elems.append(Paragraph(self._escape(para), s_body))
            elems += [
                Spacer(1, 1*cm),
                Paragraph("✦ ✦ ✦", s_sep),
                PageBreak(),
            ]

        doc.build(elems)
        print(f"  PDF gerado: {output_path}")

    @staticmethod
    def _escape(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 5 — GERADOR EPUB (ebooklib)
# ═══════════════════════════════════════════════════════════════════════════════

class EPUBGenerator:
    """Gera EPUB compatível com Calibre, Kindle e Kobo."""

    CSS = """
body {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 1em;
    line-height: 1.65;
    margin: 1.5em 2em;
    color: #1c1c1c;
    background: #ffffff;
}
h1.cover-title {
    font-size: 2em;
    text-align: center;
    color: #1a1a2e;
    margin-top: 2em;
}
h2.cover-subtitle {
    font-size: 1.4em;
    text-align: center;
    color: #6c757d;
    font-style: italic;
    margin-top: 0.5em;
}
p.cover-meta {
    text-align: center;
    font-size: 0.85em;
    color: #888;
    margin-top: 2em;
}
h2.chapter-title {
    font-size: 1.5em;
    text-align: center;
    color: #1a1a2e;
    margin-top: 3em;
    margin-bottom: 0.3em;
    font-weight: bold;
}
p.chapter-num {
    text-align: center;
    font-size: 0.9em;
    color: #6c757d;
    font-style: italic;
    margin-bottom: 1.5em;
}
p {
    text-indent: 1.5em;
    margin: 0.4em 0;
    text-align: justify;
}
hr.sep {
    border: none;
    border-top: 1px solid #c8a951;
    width: 50%;
    margin: 2em auto;
}
"""

    def generate(self, data: dict, output_path: str):
        try:
            from ebooklib import epub
        except ImportError:
            _abort("ebooklib não instalado. Execute: pip install ebooklib")

        book = epub.EpubBook()
        title = data.get("title", "FanFic")
        story_id = data.get("story_id", "")
        chapters = data.get("chapters", [])

        book.set_identifier(f"fanfic-{story_id or 'unknown'}")
        book.set_title(f"{title} — PT-BR")
        book.set_language("pt-BR")
        book.add_author("fanfiction.net")

        # CSS
        css_item = epub.EpubItem(
            uid="style", file_name="style/main.css",
            media_type="text/css", content=self.CSS,
        )
        book.add_item(css_item)

        # Capa
        cover_html = (
            "<?xml version='1.0' encoding='utf-8'?>\n"
            "<!DOCTYPE html>\n"
            '<html xmlns="http://www.w3.org/1999/xhtml">\n'
            "<head><title>Capa</title>\n"
            '<link rel="stylesheet" href="../style/main.css" type="text/css"/>\n'
            "</head>\n<body>\n"
            f'<h1 class="cover-title">{self._escape(title)}</h1>\n'
            '<h2 class="cover-subtitle">Harry Potter FanFic</h2>\n'
            '<hr class="sep"/>\n'
            f'<p class="cover-meta">{len(chapters)} cap\u00edtulos \u2022 Tradu\u00e7\u00e3o PT-BR</p>\n'
            f'<p class="cover-meta">Fonte: fanfiction.net/s/{story_id}</p>\n'
            "</body>\n</html>"
        )
        capa = epub.EpubHtml(uid="capa", file_name="capa.xhtml", title="Capa", lang="pt-BR")
        capa.content = cover_html.encode("utf-8")
        capa.add_item(css_item)
        book.add_item(capa)

        epub_chapters = [capa]
        toc_items = []

        # Capítulos
        for i, cap in enumerate(chapters, 1):
            cap_title = cap.get("title") or f"Capítulo {i}"
            paras_html = "\n".join(
                f"<p>{self._escape(p.strip())}</p>"
                for p in cap.get("paragraphs", [])
                if p.strip()
            )
            chapter_html = (
                "<?xml version='1.0' encoding='utf-8'?>\n"
                "<!DOCTYPE html>\n"
                '<html xmlns="http://www.w3.org/1999/xhtml">\n'
                f"<head><title>{self._escape(cap_title)}</title>\n"
                '<link rel="stylesheet" href="../style/main.css" type="text/css"/>\n'
                "</head>\n<body>\n"
                f'<p class="chapter-num">Cap\u00edtulo {i}</p>\n'
                f'<h2 class="chapter-title">{self._escape(cap_title)}</h2>\n'
                '<hr class="sep"/>\n'
                f"{paras_html}\n"
                "</body>\n</html>"
            )
            ch = epub.EpubHtml(
                uid=f"cap{i:03d}",
                file_name=f"cap{i:03d}.xhtml",
                title=cap_title,
                lang="pt-BR",
            )
            ch.content = chapter_html.encode("utf-8")
            ch.add_item(css_item)
            book.add_item(ch)
            epub_chapters.append(ch)
            toc_items.append(epub.Link(f"cap{i:03d}.xhtml", cap_title, f"cap{i:03d}"))

        book.toc = toc_items
        book.spine = ["nav"] + epub_chapters
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())

        epub.write_epub(output_path, book)
        print(f"  EPUB gerado: {output_path}")

    @staticmethod
    def _escape(text: str) -> str:
        return (text.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace('"', "&quot;"))


# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 6 — GERADOR AUDIOBOOK (OpenAI TTS)
# ═══════════════════════════════════════════════════════════════════════════════

class AudiobookGenerator:
    """Gera audiobook em MP3 usando OpenAI TTS-1 (um arquivo por capítulo)."""

    VOICES = ["alloy", "echo", "fable", "nova", "onyx", "shimmer"]
    TTS_MODEL = "tts-1"

    def __init__(self, api_key: str):
        try:
            import openai  # noqa
        except ImportError:
            _abort("openai não instalado. Execute: pip install openai")
        self._client = __import__("openai").OpenAI(api_key=api_key)

    @staticmethod
    def _split_into_chunks(text: str, max_chars: int = TTS_CHUNK_SIZE) -> list[str]:
        """Divide texto em chunks respeitando fronteiras de sentença."""
        sentences = re.split(r'(?<=[.!?…])\s+', text)
        chunks, current = [], ""
        for sent in sentences:
            if len(current) + len(sent) + 1 <= max_chars:
                current = (current + " " + sent).lstrip()
            else:
                if current:
                    chunks.append(current)
                # Sentença maior que max_chars: divide por vírgula ou força
                if len(sent) > max_chars:
                    for k in range(0, len(sent), max_chars):
                        chunks.append(sent[k:k + max_chars])
                else:
                    current = sent
        if current:
            chunks.append(current)
        return chunks

    def _tts_chunk(self, text: str) -> bytes:
        from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
        import openai

        @retry(
            retry=retry_if_exception_type((openai.RateLimitError, openai.APITimeoutError)),
            wait=wait_exponential(multiplier=1, min=4, max=60),
            stop=stop_after_attempt(5),
        )
        def _call():
            response = self._client.audio.speech.create(
                model=self.TTS_MODEL,
                voice=self._voice,
                input=text,
                response_format="mp3",
            )
            return response.content

        return _call()

    def _concat_mp3_chunks(self, chunks_bytes: list[bytes], output_path: str):
        """Concatena chunks MP3 usando ffmpeg (se disponível) ou concatenação binária."""
        import subprocess
        import tempfile

        if len(chunks_bytes) == 1:
            with open(output_path, "wb") as f:
                f.write(chunks_bytes[0])
            return

        # Tenta usar ffmpeg para concatenação de alta qualidade
        tmp_files: list[str] = []
        try:
            # Salva chunks em arquivos temporários
            for i, chunk in enumerate(chunks_bytes):
                tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
                tmp.write(chunk)
                tmp.close()
                tmp_files.append(tmp.name)

            # Cria arquivo de lista para ffmpeg concat demuxer
            list_file = tempfile.NamedTemporaryFile(
                mode="w", suffix=".txt", delete=False, encoding="utf-8"
            )
            for f in tmp_files:
                list_file.write(f"file '{f.replace(chr(39), chr(39)+chr(92)+chr(39)+chr(39))}'\n")
            list_file.close()
            list_path = list_file.name

            result = subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
                 "-i", list_path, "-c", "copy", output_path],
                capture_output=True, timeout=120,
            )
            if result.returncode == 0:
                return  # ffmpeg ok

            # Se ffmpeg falhou, cai no fallback
            print(f"    [AVISO] ffmpeg retornou {result.returncode} — usando concatenação binária simples.")

        except FileNotFoundError:
            print("    [AVISO] ffmpeg não encontrado no PATH — usando concatenação binária simples.")
        except Exception as e:
            print(f"    [AVISO] Erro no ffmpeg ({e}) — usando concatenação binária simples.")
        finally:
            # Limpa temporários
            for f in tmp_files:
                try:
                    os.unlink(f)
                except OSError:
                    pass
            try:
                os.unlink(list_path)
            except (OSError, NameError):
                pass

        # Fallback: concatenação binária direta (compatível com a maioria dos players)
        with open(output_path, "wb") as f:
            for chunk in chunks_bytes:
                f.write(chunk)

    def generate(self, data: dict, output_dir: str, voice: str = "nova"):
        self._voice = voice if voice in self.VOICES else "nova"
        chapters = data.get("chapters", [])
        title = data.get("title", "fanfic")
        safe_title = re.sub(r'[^\w\s-]', '', title).strip().replace(" ", "_")

        os.makedirs(output_dir, exist_ok=True)
        print(f"\n[AUDIOBOOK] Gerando {len(chapters)} capítulos | Voz: {self._voice}")

        for i, cap in enumerate(chapters, 1):
            cap_title = cap.get("title") or f"Capítulo {i}"
            full_text = f"Capítulo {i}. {cap_title}. " + " ".join(
                p.strip() for p in cap.get("paragraphs", []) if p.strip()
            )
            if not full_text.strip():
                print(f"  Cap {i:02d}: sem texto, pulando.")
                continue

            chunks = self._split_into_chunks(full_text)
            out_path = os.path.join(output_dir, f"{safe_title}_cap{i:03d}.mp3")
            print(f"  Cap {i:02d}/{len(chapters)}: '{cap_title}'"
                  f" | {len(full_text)} chars | {len(chunks)} chunks")

            chunks_bytes = []
            for j, chunk in enumerate(chunks, 1):
                print(f"    Chunk {j}/{len(chunks)}...", end=" ", flush=True)
                try:
                    data_bytes = self._tts_chunk(chunk)
                    chunks_bytes.append(data_bytes)
                    print("OK")
                except Exception as e:
                    print(f"ERRO: {e}")

            if chunks_bytes:
                self._concat_mp3_chunks(chunks_bytes, out_path)
                print(f"    Salvo: {out_path}")

        print(f"\n  Audiobook concluído em: {output_dir}")


# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 7 — ESTIMATIVA DE CUSTO
# ═══════════════════════════════════════════════════════════════════════════════

def _estimate_translation_cost(data: dict, cache: _TranslationCache | None) -> tuple[int, float]:
    """Retorna (tokens_estimados, custo_usd) para tradução do conteúdo não cacheado."""
    total_chars = 0
    for cap in data.get("chapters", []):
        for p in cap.get("paragraphs", []):
            if cache is None or cache.get(p) is None:
                total_chars += len(p)
        title = cap.get("title", "")
        if title and (cache is None or cache.get(title) is None):
            total_chars += len(title)

    # Regra empírica: ~1 token por 4 chars de entrada
    # Output é ~1.2x o input (tradução ligeiramente mais longa)
    tokens_in  = total_chars // 4
    tokens_out = int(tokens_in * 1.2)
    cost = (tokens_in / 1_000_000 * PRICE_INPUT_PER_1M
            + tokens_out / 1_000_000 * PRICE_OUTPUT_PER_1M)
    return tokens_in + tokens_out, cost


def _estimate_tts_cost(data: dict) -> tuple[int, float]:
    """Retorna (total_chars, custo_usd) para TTS do conteúdo traduzido."""
    total_chars = sum(
        len(p)
        for cap in data.get("chapters", [])
        for p in cap.get("paragraphs", [])
        if p.strip()
    )
    cost = total_chars / 1_000_000 * PRICE_TTS_PER_1M
    return total_chars, cost


# ═══════════════════════════════════════════════════════════════════════════════
# SEÇÃO 8 — HELPERS / MENU INTERATIVO
# ═══════════════════════════════════════════════════════════════════════════════

def _abort(msg: str):
    print(f"\n[ERRO FATAL] {msg}")
    sys.exit(1)


def _input_yn(prompt: str, default: bool = True) -> bool:
    hint = "[S/n]" if default else "[s/N]"
    while True:
        resp = input(f"{prompt} {hint}: ").strip().lower()
        if resp == "":
            return default
        if resp in ("s", "sim", "y", "yes"):
            return True
        if resp in ("n", "nao", "não", "no"):
            return False
        print("  Responda S ou N.")


def _choose(prompt: str, options: list[str], default_idx: int = 0) -> str:
    for i, opt in enumerate(options):
        marker = " (padrão)" if i == default_idx else ""
        print(f"  {i+1}. {opt}{marker}")
    while True:
        resp = input(f"{prompt} [1-{len(options)}]: ").strip()
        if resp == "" and 0 <= default_idx < len(options):
            return options[default_idx]
        if resp.isdigit() and 1 <= int(resp) <= len(options):
            return options[int(resp) - 1]
        print(f"  Escolha entre 1 e {len(options)}.")


def _banner():
    print("""
╔══════════════════════════════════════════════════════════════╗
║           ✦  FanFic Tradutor Expert  ✦                       ║
║  Scrape · Tradução GPT-4o · PDF · EPUB · Audiobook           ║
║  Glossário oficial Harry Potter PT-BR integrado              ║
╚══════════════════════════════════════════════════════════════╝
""")


def main():
    _banner()

    # ── 1. URL / Story ID ───────────────────────────────────────────────────
    print("─── Configuração ───────────────────────────────────────────────")
    url_input = input("URL ou Story ID do fanfiction.net: ").strip()
    if not url_input:
        _abort("URL/Story ID não pode ser vazio.")
    story_id = FanFicScraper.extract_story_id(url_input)

    # ── 2. API Key ──────────────────────────────────────────────────────────
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if api_key:
        print(f"  API Key: detectada na variável de ambiente OPENAI_API_KEY (****{api_key[-4:]})")
    else:
        api_key = getpass.getpass("  OpenAI API Key (entrada oculta): ").strip()
    if not api_key:
        _abort("API Key não pode ser vazia.")

    # ── 3. Diretório de saída ───────────────────────────────────────────────
    output_dir_input = input("  Diretório de saída [Desktop atual]: ").strip()
    output_dir = output_dir_input if output_dir_input else str(Path(__file__).parent)
    os.makedirs(output_dir, exist_ok=True)

    # ── 4. Ações a executar ─────────────────────────────────────────────────
    print("\n─── O que deseja executar? ─────────────────────────────────────")
    do_scrape  = _input_yn("1. Scrape (baixar capítulos do site)?", default=True)
    do_translate = _input_yn("2. Traduzir com GPT-4o?", default=True)
    do_pdf  = _input_yn("3. Gerar PDF?", default=True)
    do_epub = _input_yn("4. Gerar EPUB?", default=True)
    do_audio = _input_yn("5. Gerar Audiobook (tem custo adicional)?", default=False)

    voice = "nova"
    if do_audio:
        print("\n  Vozes disponíveis para o audiobook:")
        voice = _choose("  Escolha a voz", AudiobookGenerator.VOICES, default_idx=3)

    # ── 5. Paths de arquivos ────────────────────────────────────────────────
    raw_json_path   = os.path.join(output_dir, f"fanfic_{story_id}_raw.json")
    pt_json_path    = os.path.join(output_dir, f"fanfic_{story_id}_pt.json")
    cache_json_path = os.path.join(output_dir, "traducao_cache.json")
    audiobook_dir   = os.path.join(output_dir, f"audiobook_{story_id}")

    # ── 6. Scrape ───────────────────────────────────────────────────────────
    if do_scrape:
        # Verifica se já existe
        if os.path.exists(raw_json_path):
            reuse = _input_yn(
                f"\n  Arquivo '{raw_json_path}' já existe. Reusar (não re-baixar)?",
                default=True,
            )
            if reuse:
                print("  Reusando dados existentes.")
                do_scrape = False

    if do_scrape:
        print("\n[SCRAPER] Iniciando download...")
        scraper = FanFicScraper(story_id)
        raw_data = scraper.scrape_all()
        scraper.save_json(raw_data, raw_json_path)
    else:
        if not os.path.exists(raw_json_path):
            _abort(f"Arquivo de dados não encontrado: {raw_json_path}")
        with open(raw_json_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
        print(f"  Dados carregados: {len(raw_data.get('chapters',[]))} capítulos")

    # ── 7. Tradução ─────────────────────────────────────────────────────────
    if do_translate:
        # Verifica se já existe tradução
        if os.path.exists(pt_json_path):
            reuse = _input_yn(
                f"\n  Arquivo traduzido '{pt_json_path}' já existe. Reusar?",
                default=True,
            )
            if reuse:
                with open(pt_json_path, "r", encoding="utf-8") as f:
                    pt_data = json.load(f)
                print(f"  Tradução existente carregada: {len(pt_data.get('chapters',[]))} capítulos")
                do_translate = False

    if do_translate:
        cache = _TranslationCache(cache_json_path)
        tokens_est, cost_est = _estimate_translation_cost(raw_data, cache)

        print(f"""
  ⚠️  Estimativa de custo da TRADUÇÃO:
     Tokens estimados (in+out): ~{tokens_est:,}
     Custo estimado:            ~USD ${cost_est:.2f}
     (GPT-4o: $2.50/1M input · $10.00/1M output)
     Parágrafos já em cache serão pulados automaticamente.
""")
        confirma = _input_yn("  Confirmar e iniciar tradução?", default=True)
        if not confirma:
            print("  Tradução cancelada pelo usuário.")
            do_translate = False
            if os.path.exists(pt_json_path):
                with open(pt_json_path, "r", encoding="utf-8") as f:
                    pt_data = json.load(f)
            else:
                pt_data = raw_data  # usa original sem tradução
        else:
            print("\n[TRADUTOR] Iniciando tradução com GPT-4o...")
            t0 = time.time()
            translator = OpenAITranslator(api_key)
            pt_data = translator.translate_all(raw_data, cache)
            cache.flush()
            with open(pt_json_path, "w", encoding="utf-8") as f:
                json.dump(pt_data, f, ensure_ascii=False, indent=2)
            print(f"  Tradução concluída em {time.time()-t0:.1f}s")
            print(f"  Dados traduzidos salvos: {pt_json_path}")
    else:
        if "pt_data" not in dir():
            if os.path.exists(pt_json_path):
                with open(pt_json_path, "r", encoding="utf-8") as f:
                    pt_data = json.load(f)
            else:
                pt_data = raw_data  # fallback: sem tradução

    # ── 8. PDF ──────────────────────────────────────────────────────────────
    if do_pdf:
        safe = re.sub(r'[^\w\s-]', '', pt_data.get("title", "fanfic")).strip().replace(" ", "_")
        pdf_path = os.path.join(output_dir, f"{safe}_PT.pdf")
        print(f"\n[PDF] Gerando {pdf_path} ...")
        PDFGenerator().generate(pt_data, pdf_path)

    # ── 9. EPUB ─────────────────────────────────────────────────────────────
    if do_epub:
        safe = re.sub(r'[^\w\s-]', '', pt_data.get("title", "fanfic")).strip().replace(" ", "_")
        epub_path = os.path.join(output_dir, f"{safe}_PT.epub")
        print(f"\n[EPUB] Gerando {epub_path} ...")
        EPUBGenerator().generate(pt_data, epub_path)

    # ── 10. Audiobook ────────────────────────────────────────────────────────
    if do_audio:
        total_chars, cost_tts = _estimate_tts_cost(pt_data)
        print(f"""
  ⚠️  Estimativa de custo do AUDIOBOOK:
     Total de caracteres: ~{total_chars:,}
     Custo estimado:      ~USD ${cost_tts:.2f}
     (TTS-1: $15.00 / 1M caracteres)
""")
        confirma_audio = _input_yn("  Confirmar e iniciar geração do audiobook?", default=False)
        if confirma_audio:
            print(f"\n[AUDIOBOOK] Gerando em: {audiobook_dir}")
            AudiobookGenerator(api_key).generate(pt_data, audiobook_dir, voice=voice)
        else:
            print("  Audiobook cancelado pelo usuário.")

    # ── Resumo Final ─────────────────────────────────────────────────────────
    print("\n╔══════════════════════════════════════════════════════════════╗")
    print("║                    Processamento Concluído!                  ║")
    print("╠══════════════════════════════════════════════════════════════╣")
    for label, path, enabled in [
        ("Dados brutos    ", raw_json_path, True),
        ("Dados traduzidos", pt_json_path, os.path.exists(pt_json_path)),
        ("Cache tradução  ", cache_json_path, os.path.exists(cache_json_path)),
    ]:
        if enabled and os.path.exists(path):
            print(f"║  {label}: {os.path.basename(path)}")
    if do_pdf:
        safe = re.sub(r'[^\w\s-]', '', pt_data.get("title", "fanfic")).strip().replace(" ", "_")
        print(f"║  PDF            : {safe}_PT.pdf")
    if do_epub:
        safe = re.sub(r'[^\w\s-]', '', pt_data.get("title", "fanfic")).strip().replace(" ", "_")
        print(f"║  EPUB           : {safe}_PT.epub")
    if do_audio and confirma_audio if do_audio else False:
        print(f"║  Audiobook      : {audiobook_dir}/")
    print("╚══════════════════════════════════════════════════════════════╝\n")


if __name__ == "__main__":
    main()
