from pathlib import Path
import os
import re
import numpy as np
import shutil
import json
import threading
import queue as queue_module
import sys
from timeit import default_timer as timer
from datetime import datetime
from time import sleep
import pandas as pd
from playwright.sync_api import sync_playwright
import tkinter as tk
from tkinter import ttk, messagebox
import ctypes

from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

def criar_campo_data_hora(parent, valor_inicial=None):
    """
    Cria um conjunto de entradas para data e hora com formatação fixa.
    Retorna: (frame, funcao_set, funcao_get, funcao_set_now)
        - funcao_set: recebe um objeto datetime e preenche os campos.
        - funcao_get: retorna um objeto datetime ou None se incompleto/inválido.
        - funcao_set_now: preenche com a data/hora atual.
    """
    frame = ttk.Frame(parent)

    # Variáveis para cada parte
    dia_var = tk.StringVar()
    mes_var = tk.StringVar()
    ano_var = tk.StringVar()
    hora_var = tk.StringVar()
    min_var = tk.StringVar()
    seg_var = tk.StringVar()

    # Função de validação: apenas dígitos e respeita o comprimento máximo
    def validar_entrada(texto, max_len):
        return len(texto) <= max_len and (texto == "" or texto.isdigit())

    # Registra as validações
    vcmd_dia = (parent.register(lambda p: validar_entrada(p, 2)), '%P')
    vcmd_mes = (parent.register(lambda p: validar_entrada(p, 2)), '%P')
    vcmd_ano = (parent.register(lambda p: validar_entrada(p, 4)), '%P')
    vcmd_hora = (parent.register(lambda p: validar_entrada(p, 2)), '%P')
    vcmd_min = (parent.register(lambda p: validar_entrada(p, 2)), '%P')
    vcmd_seg = (parent.register(lambda p: validar_entrada(p, 2)), '%P')

    # Função para avançar para o próximo campo automaticamente
    def avancar_proximo(event, proximo_widget):
        atual = event.widget
        if len(atual.get()) == atual.cget('width'):
            proximo_widget.focus()

    # Cria os campos de entrada
    dia_entry = ttk.Entry(frame, width=2, justify='center',
                          textvariable=dia_var, validate='key',
                          validatecommand=vcmd_dia)
    dia_entry.pack(side='left')
    dia_entry.bind('<KeyRelease>', lambda e: avancar_proximo(e, mes_entry))

    ttk.Label(frame, text="/").pack(side='left')

    mes_entry = ttk.Entry(frame, width=2, justify='center',
                          textvariable=mes_var, validate='key',
                          validatecommand=vcmd_mes)
    mes_entry.pack(side='left')
    mes_entry.bind('<KeyRelease>', lambda e: avancar_proximo(e, ano_entry))

    ttk.Label(frame, text="/").pack(side='left')

    ano_entry = ttk.Entry(frame, width=4, justify='center',
                          textvariable=ano_var, validate='key',
                          validatecommand=vcmd_ano)
    ano_entry.pack(side='left')
    ano_entry.bind('<KeyRelease>', lambda e: avancar_proximo(e, hora_entry))

    ttk.Label(frame, text="  ").pack(side='left')  # Espaço entre data e hora

    hora_entry = ttk.Entry(frame, width=2, justify='center',
                           textvariable=hora_var, validate='key',
                           validatecommand=vcmd_hora)
    hora_entry.pack(side='left')
    hora_entry.bind('<KeyRelease>', lambda e: avancar_proximo(e, min_entry))

    ttk.Label(frame, text=":").pack(side='left')

    min_entry = ttk.Entry(frame, width=2, justify='center',
                          textvariable=min_var, validate='key',
                          validatecommand=vcmd_min)
    min_entry.pack(side='left')
    min_entry.bind('<KeyRelease>', lambda e: avancar_proximo(e, seg_entry))

    ttk.Label(frame, text=":").pack(side='left')

    seg_entry = ttk.Entry(frame, width=2, justify='center',
                          textvariable=seg_var, validate='key',
                          validatecommand=vcmd_seg)
    seg_entry.pack(side='left')

    # Função para preencher com um datetime
    def set_datetime(dt):
        if isinstance(dt, datetime):
            dia_var.set(f"{dt.day:02d}")
            mes_var.set(f"{dt.month:02d}")
            ano_var.set(f"{dt.year:04d}")
            hora_var.set(f"{dt.hour:02d}")
            min_var.set(f"{dt.minute:02d}")
            seg_var.set(f"{dt.second:02d}")
        else:
            # Limpar
            dia_var.set("")
            mes_var.set("")
            ano_var.set("")
            hora_var.set("")
            min_var.set("")
            seg_var.set("")

    # Função para obter datetime (retorna None se incompleto ou inválido)
    def get_datetime():
        # Se algum campo estiver vazio, retorna None
        if (dia_var.get() == "" or mes_var.get() == "" or ano_var.get() == "" or
            hora_var.get() == "" or min_var.get() == "" or seg_var.get() == ""):
            return None

        try:
            dia = int(dia_var.get())
            mes = int(mes_var.get())
            ano = int(ano_var.get())
            hora = int(hora_var.get())
            minuto = int(min_var.get())
            segundo = int(seg_var.get())
            return datetime(ano, mes, dia, hora, minuto, segundo)
        except ValueError:
            return None

    # Função para definir data/hora atual
    def set_now():
        set_datetime(datetime.now())

    # Inicializa com valor se fornecido
    if valor_inicial:
        set_datetime(valor_inicial)

    return frame, set_datetime, get_datetime, set_now

# Constants from Win32 API
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

def prevent_sleep_windows(enable=True):
    """
    Enable or disable sleep prevention on Windows.
    When enable=True, keeps system and display awake.
    """
    ctypes.windll.kernel32.SetThreadExecutionState(
        ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED if enable
        else ES_CONTINUOUS
    )

# --- Constants and Paths ---
logs_diretorio = Path.cwd() / 'Logs'
AUTH_STATE_FILE = Path.cwd() / 'auth_state.json'
CONFIG_FILE = Path.cwd() / 'config.json'

# Load config early so module-level constants can use it
_cfg = {}
if CONFIG_FILE.exists():
    with open(CONFIG_FILE, 'r', encoding='utf-8') as _f:
        _cfg = json.load(_f)

SAP_FIORI_URL = _cfg.get("sap_url", "https://YOUR-SAP-FIORI-URL/sap/bc/ui2/flp/FioriLaunchpad.html")
DEFAULT_EMPRESAS = _cfg.get("empresas", ["EMPRESA_A", "EMPRESA_B", "EMPRESA_C"])
dir_arquivo_base = _cfg.get("base_path", r"\\SERVER\SHARE")

GL_BANK_EXPENSE_DEBIT  = _cfg.get("gl_accounts", {}).get("bank_expense_debit",  "XXXXXXXX")
GL_AUTO_INCOME_CREDIT  = _cfg.get("gl_accounts", {}).get("auto_income_credit",  "XXXXXXXX")
SPECIAL_COMPANY_CODE   = _cfg.get("special_company_code", "")
PEP_DESPESAS           = _cfg.get("pep_codes", {}).get("despesas",   "YOUR_PEP_CODE")
PEP_RENDIMENTO         = _cfg.get("pep_codes", {}).get("rendimento", "YOUR_PEP_CODE")
remesas_importar_area = Path.cwd() / 'Remessas para importar'
if not remesas_importar_area.exists():
    remesas_importar_area.mkdir()
remesas_importar = remesas_importar_area

pasta_base = Path.cwd() / 'status.txt'
if not pasta_base.exists():
    with open(pasta_base, "w") as f:
        f.write(str(datetime.now()))

with open(pasta_base, "r") as file:
    ts_raw = file.readline().strip()
    try:
        ultima_verificacao = datetime.strptime(ts_raw, "%Y-%m-%d %H:%M:%S.%f")
    except ValueError:
        ultima_verificacao = datetime.strptime(ts_raw, "%Y-%m-%d %H:%M:%S")

# --- Message type constants for progress UI ---
MSG_INFO = "info"
MSG_SUCCESS = "success"
MSG_WARNING = "warning"
MSG_ERROR = "error"
MSG_PHASE = "phase"
MSG_COUNTER = "counter"
MSG_DONE = "done"
MSG_WAIT = "wait"


# --- QueueWriter: redirects print() to GUI queue ---
class QueueWriter:
    def __init__(self, msg_queue):
        self.msg_queue = msg_queue
        self.buffer = ""

    def write(self, text):
        self.buffer += text
        while '\n' in self.buffer:
            line, self.buffer = self.buffer.split('\n', 1)
            line = line.strip()
            if line:
                level = self._detect_level(line)
                ts = datetime.now().strftime("%H:%M:%S")
                self.msg_queue.put((level, {"text": line, "timestamp": ts}))
        return len(text)

    def _detect_level(self, text):
        t = text.lower()
        if any(k in t for k in ['erro', 'error']):
            return MSG_ERROR
        if any(k in t for k in ['warning', 'indisponível', 'inacessível', 'revertido']):
            return MSG_WARNING
        if any(k in t for k in ['sucesso', 'concluído', 'restaurada', 'salva', 'processados',
                                  'foram processados']):
            return MSG_SUCCESS
        return MSG_INFO

    def flush(self):
        pass


# --- Config Management ---
def load_config():
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"headless": False, "empresas": DEFAULT_EMPRESAS.copy()}


def save_config(config):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


# --- Authentication ---
def perform_login(page, email, password):
    page.goto(SAP_FIORI_URL, wait_until="domcontentloaded", timeout=60000)
    # Wait for email field and fill it
    email_input = page.locator("#i0116")
    email_input.wait_for(state="visible", timeout=30000)
    email_input.fill(email)  # Use fill() instead of type() for reliability
    
    # Click Next
    next_button = page.locator("#idSIButton9")
    next_button.click()

    # Wait for password field and fill it
    password_input = page.locator("#i0118")
    password_input.wait_for(state="visible", timeout=30000)
    password_input.fill(password)
    page.wait_for_timeout(1000)

    # Click Sign in
    sign_in_button = page.locator("#idSIButton9")
    sign_in_button.click()

    # Wait for "Stay signed in?" prompt and confirm
    page.wait_for_timeout(1000)
    stay_signed_in_button = page.locator("#idSIButton9")
    stay_signed_in_button.wait_for(state="visible", timeout=30000)
    stay_signed_in_button.click()

    page.wait_for_load_state("domcontentloaded")


def get_authenticated_context(pw, headless=False, credentials=None):
    browser = pw.chromium.launch(
        headless=headless,
        args=['--ignore-certificate-errors', '--allow-running-insecure-content']
    )

    if AUTH_STATE_FILE.exists():
        try:
            context = browser.new_context(
                storage_state=str(AUTH_STATE_FILE),
                viewport={"width": 1920, "height": 1080},
                ignore_https_errors=True,
                accept_downloads=True
            )
            page = context.new_page()
            page.goto(SAP_FIORI_URL, wait_until="domcontentloaded", timeout=60000)

            if "login.microsoftonline.com" not in page.url:
                print("Sessão restaurada com sucesso")
                return browser, context, page

            page.close()
            context.close()
            print("Sessão expirada, realizando login...")
        except Exception:
            print("Erro ao restaurar sessão, realizando login...")

    if not credentials or not credentials.get("email") or not credentials.get("password"):
        browser.close()
        raise RuntimeError(
            "Sessão expirada e credenciais não fornecidas. "
            "Limpe a sessão no menu e insira suas credenciais."
        )

    context = browser.new_context(
        viewport={"width": 1920, "height": 1080},
        ignore_https_errors=True,
        accept_downloads=True
    )
    page = context.new_page()
    perform_login(page, credentials["email"], credentials["password"])

    context.storage_state(path=str(AUTH_STATE_FILE))
    print("Login realizado e sessão salva")

    return browser, context, page


# --- File Search ---
n_arquivos_processados = 0
n_arquivos_verificados = 0
lista_de_arquivos_processados = []


def procurar_arquivos(empresas, ultima_verif):
    global n_arquivos_processados, n_arquivos_verificados, lista_de_arquivos_processados

    if len(empresas) == 0:
        with os.scandir(dir_arquivo_base) as entries:
            lista_de_pastas = [entry.name for entry in entries if entry.is_dir()]
    else:
        lista_de_pastas = empresas

    pastanao_acessivel = 0
    try:
        for pasta in lista_de_pastas:
            dir_extrato = dir_arquivo_base + "\\" + pasta + "\\EXTRATO"
            if not os.path.exists(dir_extrato):
                print(f"Erro: Pasta {dir_extrato} inacessível ou não encontrada.")
                pastanao_acessivel += 1
            else:
                with os.scandir(dir_extrato) as entries:
                    lista_de_arquivos = [(entry.path, entry.stat().st_mtime)
                                         for entry in entries if entry.is_file()]
                lista_de_arquivos.sort(key=lambda x: x[1], reverse=True)
                data_de_verificacao = int(ultima_verif.timestamp())
                for caminho_arquivo, data_de_criacao in lista_de_arquivos:
                    try:
                        n_arquivos_verificados += 1
                        if int(data_de_criacao) > int(data_de_verificacao):
                            print(f'{caminho_arquivo}')
                            n_arquivos_processados += 1
                            lista_de_arquivos_processados.append(caminho_arquivo)
                        else:
                            break
                    except FileNotFoundError:
                        print(f"Warning: File {caminho_arquivo} not found (possibly deleted/moved).")

            dir_pagamento = dir_arquivo_base + "\\" + pasta + "\\PAGAMENTO\\RETORNO"
            if not os.path.exists(dir_pagamento):
                print(f"Erro: Pasta {dir_pagamento} inacessível ou não encontrada.")
            else:
                with os.scandir(dir_pagamento) as entries:
                    lista_de_arquivos = [(entry.path, entry.stat().st_mtime)
                                         for entry in entries if entry.is_file()]
                lista_de_arquivos.sort(key=lambda x: x[1], reverse=True)
                data_de_verificacao = int(ultima_verif.timestamp())
                for caminho_arquivo, data_de_criacao in lista_de_arquivos:
                    try:
                        n_arquivos_verificados += 1
                        if int(data_de_criacao) > int(data_de_verificacao):
                            print(f'{caminho_arquivo}')
                            n_arquivos_processados += 1
                            lista_de_arquivos_processados.append(caminho_arquivo)
                        else:
                            break
                    except FileNotFoundError:
                        print(f"Warning: File {caminho_arquivo} not found (possibly deleted/moved).")

        for arquivo in lista_de_arquivos_processados:
            shutil.copy2(arquivo, remesas_importar)

        if pastanao_acessivel > 0:
            print('alguma pasta está indisponível, todo o processo é revertido')
            for file_path in remesas_importar_area.rglob("*"):
                os.remove(file_path)

        print(f'{n_arquivos_processados} processados')

    except Exception:
        print('Erro no processo')


# --- Upload Files to SAP ---
def subir_arquivos_sap(pw, headless, credentials):
    for file in os.listdir(remesas_importar):
        if len(file) > 49:
            os.rename(remesas_importar / file, remesas_importar / file[:45])

    ARQUIVOS_PARA_SUBIR = [str(fp) for fp in remesas_importar_area.rglob("*")]

    for attempt in range(4):
        browser = None
        try:
            if len(ARQUIVOS_PARA_SUBIR) > 0:
                browser, context, page = get_authenticated_context(
                    pw, headless=headless, credentials=credentials
                )
                context.set_default_timeout(10000)
                print('ACESSANDO O SAP')

                # Click the upload tile
                upload_tile = page.locator("[id='__tile43-title-inner']")
                upload_tile.wait_for(state="visible", timeout=20000)
                upload_tile.click()

                # Click the Upload button in the list report
                upload_button = page.locator(
                    "[id='fin.ar.incomingpaymentfiles.manage::sap.suite.ui.generic.template"
                    ".ListReport.view.ListReport::C_IncomingPaymentFile--UploadButton-inner']"
                )
                upload_button.wait_for(state="visible", timeout=20000)
                upload_button.click()

                # Select file type from the dialog
                file_type_item = page.locator(
                    "[id='UploadDialog--fileTypeListStandardListItemId-UploadDialog--fileTypeList-0']"
                )
                file_type_item.wait_for(state="visible", timeout=10000)
                file_type_item.click()

                print('SELECIONANDO OS ARQUIVOS')
                ARQUIVOS_PARA_SUBIR = [str(fp) for fp in remesas_importar_area.rglob("*")]
                print(f'{len(ARQUIVOS_PARA_SUBIR)} SELECIONADOS')

                # Set files on the hidden file input
                file_uploader = page.locator("[id='UploadDialog--UploadCollection-2-uploader-fu']")
                file_uploader.wait_for(state="attached", timeout=10000)
                file_uploader.set_input_files(ARQUIVOS_PARA_SUBIR)
                page.wait_for_timeout(3000)

                print('SUBINDO OS ARQUIVOS')

                # Confirm the upload
                upload_submit_button = page.locator("[id='UploadDialog--uploadButton-inner']")
                upload_submit_button.wait_for(state="visible", timeout=10000)
                upload_submit_button.click()
                page.wait_for_timeout(3000)

                context.storage_state(path=str(AUTH_STATE_FILE))
                browser.close()

                NUMBEROFILES = 0
                for file_path in remesas_importar_area.rglob("*"):
                    os.remove(file_path)
                    NUMBEROFILES += 1

                print(f'{NUMBEROFILES} FORAM PROCESSADOS')
                    # Update status.txt with current timestamp
                with open(pasta_base, "w") as f:
                    f.write(str(datetime.now()))
                break
        except Exception as e:
            print(f'ERRO AO SUBIR ARQUIVOS NO SAP: {e}')
            if browser:
                try:
                    browser.close()
                except Exception:
                    pass
            continue


# --- GL Document Form Filling Helper ---
def preencher_lancamento_gl(page, data_str, empresa, referencia, texto_cabecalho,
                            conta_razao_credit, conta_razao_debit, valor, tipo):
    timeout = 60000

    # Data do Documento
    page.locator("input[id*='documentDate-datePicker-inner']").fill(
        data_str, timeout=timeout)
    page.wait_for_timeout(800)

    # Data de Lançamento
    page.locator("input[id*='postingDate-datePicker-inner']").fill(
        data_str, timeout=timeout)
    page.wait_for_timeout(800)

    # Tipo de Lançamento
    page.locator("input[id*='accountingDocumentType-input-inner']").fill(
        'FI', timeout=timeout)
    page.wait_for_timeout(800)

    # Empresa
    page.locator("input[id*='sfHeaderCompanyCode-input-inner']").fill(
        empresa, timeout=timeout)
    page.wait_for_timeout(800)

    # Referência
    page.locator("input[id*='sdocumentReferenceID-input-inner']").fill(
        referencia, timeout=timeout)
    page.wait_for_timeout(800)

    # Texto de Cabeçalho
    page.locator("input[id*='sfHeaderAccountingDocumentHeaderText-input-inner']").fill(
        texto_cabecalho, timeout=timeout)
    page.wait_for_timeout(800)

    # Empresa nos campos CrossCompanyCode
    empresa_fields = page.locator("input[id*='CrossCompanyCode'][type='text']")
    empresa_fields.first.wait_for(state="attached", timeout=timeout)
    empresa_fields.nth(0).fill(empresa)
    empresa_fields.nth(1).fill(empresa)
    page.wait_for_timeout(800)

    # Conta do Razão
    conta_fields = page.locator("input[id*='GLAccount'][aria-required='true']")
    conta_fields.first.wait_for(state="attached", timeout=timeout)

    conta_fields.nth(0).fill(str(conta_razao_credit))
    page.wait_for_timeout(800)

    conta_fields.nth(1).fill(str(conta_razao_debit))
    page.wait_for_timeout(800)

    # Valores

    valor_formatado = str(abs(valor)).replace('.', ',')

    credito_field = page.locator("input[id*='CreditAmountInTransCrcy'][type='text']")
    credito_field.nth(0).fill(valor_formatado, timeout=timeout)
    page.wait_for_timeout(800)

    debito_fields = page.locator("input[id*='DebitAmountInTransCrcy'][type='text']")
    debito_fields.nth(1).fill(valor_formatado, timeout=timeout)
    page.wait_for_timeout(800)


    if SPECIAL_COMPANY_CODE and empresa == SPECIAL_COMPANY_CODE:
        if tipo == "despesas":
            # Expande a seção clicando no primeiro botão de expandir
            expandir = page.locator("xpath=//span[contains(@id, 'expandButton-img') and contains(@class, 'sapUiIcon')]").all()
            if len(expandir) >= 1:
                expandir[1].click()
                page.wait_for_timeout(800)   # Aguarda a expansão (ou use wait_for_selector)

            # Preenche o campo PEP
            pep = page.locator("xpath=//input[contains(@id, 'codingBlockGroupElement_WBSElement-input-inner') and @type='text']")
            pep.scroll_into_view_if_needed()
            pep.fill(PEP_DESPESAS)

        elif tipo == 'rendimento':
            # Expande a seção clicando no primeiro botão de expandir
            expandir = page.locator("xpath=//span[contains(@id, 'expandButton-img') and contains(@class, 'sapUiIcon')]").all()
            if len(expandir) >= 1:
                expandir[0].click()
                page.wait_for_timeout(800)   # Aguarda a expansão (ou use wait_for_selector)

            # Preenche o campo PEP
            pep = page.locator("xpath=//input[contains(@id, 'codingBlockGroupElement_WBSElement-input-inner') and @type='text']")
            pep.scroll_into_view_if_needed()
            pep.fill(PEP_RENDIMENTO)
        
        else:
            pass

    # Publicar
    page.locator("[id*='fin.gl.documentpost.btnPost-BDI-content']").click(timeout=timeout)

    # OK
    page.locator(
        "xpath=//span[contains(@class, 'sapMBtnInner')]//bdi[text()='OK']"
    ).click(timeout=timeout)


# --- Accounting Entries Processing ---
def excluir_apl_res_aut(pw, headless, credentials):
    browser = None
    try:
        current_directory = Path.cwd()
        browser, context, page = get_authenticated_context(
            pw, headless=headless, credentials=credentials
        )
        context.set_default_timeout(20000)

        print('ACESSANDO O SAP')
        page.wait_for_timeout(2000)
        # Navigate to GL view
        page.goto(SAP_FIORI_URL + "#GLAccount-displayGLLineItemPostingView&/")

        # Select page variant
        page_variant_trigger = page.locator(
            "[id='fin.gl.entryview.display::sap.suite.ui.generic.template.ListReport"
            ".view.ListReport::C_OperationalAcctgDocBrowserResults"
            "--template::PageVariant-trigger-inner']"
        )
        page_variant_trigger.wait_for(state="visible", timeout=15000)
        page_variant_trigger.click()

        page.wait_for_timeout(2000)

        # Select variant item 6
        variant_item_6 = page.locator(
            "[id='fin.gl.entryview.display::sap.suite.ui.generic.template.ListReport"
            ".view.ListReport::C_OperationalAcctgDocBrowserResults"
            "--template::PageVariant-trigger-item-7']"
        )
        variant_item_6.wait_for(state="visible", timeout=10000)
        variant_item_6.click()

        page.wait_for_timeout(2000)

        # Select list variant
        list_variant_trigger = page.locator(
            "[id='fin.gl.entryview.display::sap.suite.ui.generic.template.ListReport"
            ".view.ListReport::C_OperationalAcctgDocBrowserResults"
            "--listReport-variant-text-inner']"
        )
        list_variant_trigger.wait_for(state="visible", timeout=10000)
        list_variant_trigger.click()

        page.wait_for_timeout(2000)

        # Select list variant item 3
        list_variant_item_3 = page.locator(
            "[id='fin.gl.entryview.display::sap.suite.ui.generic.template.ListReport"
            ".view.ListReport::C_OperationalAcctgDocBrowserResults"
            "--listReport-variant-trigger-item-3']"
        )
        list_variant_item_3.wait_for(state="visible", timeout=10000)
        list_variant_item_3.click()

        page.wait_for_timeout(2000)

        # Start search
        search_button = page.locator(
            "[id='fin.gl.entryview.display::sap.suite.ui.generic.template.ListReport"
            ".view.ListReport::C_OperationalAcctgDocBrowserResults"
            "--listReportFilter-btnGo-BDI-content']"
        )
        search_button.wait_for(state="visible", timeout=10000)
        search_button.click()

        page.wait_for_timeout(6000)

        # Download Excel
        excel_file_path = current_directory / "Documentos contábeis.xlsx"

        with page.expect_download(timeout=30000) as download_info:
            excel_export_button = page.locator(
                "[id='fin.gl.entryview.display::sap.suite.ui.generic.template.ListReport"
                ".view.ListReport::C_OperationalAcctgDocBrowserResults"
                "--listReport-btnExcelExport-internalSplitBtn-textButton-inner']"
            )
            excel_export_button.wait_for(state="visible", timeout=10000)
            excel_export_button.click()

        download = download_info.value
        download.save_as(str(excel_file_path))

        # --- Data Processing (business logic unchanged) ---

        # --- Data Processing (business logic unchanged em torno disso) ---
        tabela = pd.read_excel(excel_file_path)
        tabela = pd.DataFrame(tabela)
        os.remove(excel_file_path)

        # 1) Ler arquivo Lançamentos.txt em dict -> {chave: [acao, ...]}
        lancamentos = {}
        arquivo_lancamentos = Path.cwd() / 'Lançamentos.txt'
        with open(arquivo_lancamentos, "r", encoding="utf-8") as file:
            for line in file:
                if ":" in line:
                    key, rest = line.strip().split(":", 1)
                    parts = [part.strip() for part in rest.split(",")]
                    lancamentos[key.strip()] = parts

        # 2) Preparar regex para chaves com curinga *** (ordem do arquivo importa)
        regex_lancamentos = []
        for chave, valor in lancamentos.items():
            # Escape total e troca *** -> .*
            pattern = re.escape(chave).replace(r'\*\*\*', '.*')
            # Âncoras para casar a string inteira
            regex_lancamentos.append((re.compile(f"^{pattern}$"), valor[0]))

        # 3) Função de mapeamento: tenta exato, depois regex
        def mapear_acao(texto: str):
            if texto is None or (isinstance(texto, float) and pd.isna(texto)):
                return np.nan
            s = str(texto).strip()

            # 3.1 Tenta match exato
            if s in lancamentos:
                return lancamentos[s][0] if lancamentos[s] else np.nan

            # 3.2 Tenta regex (na ordem definida no arquivo)
            for pattern, acao in regex_lancamentos:
                if pattern.match(s):
                    return acao

            return np.nan

        # 4) Filtrar/transformar tabela e aplicar mapeamento
        tabela_lancamentos = tabela.copy()

        # Normalizações (como no seu código)
        tabela_lancamentos['Conta do Razão'] = tabela_lancamentos['Conta do Razão'].astype(str).str[:8]
        tabela_lancamentos['Empresa'] = tabela_lancamentos['Empresa'].astype(str).str[:4]

        # Gerar coluna 'Acao' com fallback para regex
        tabela_lancamentos['Acao'] = tabela_lancamentos['Txt.it.partida indv.'].apply(mapear_acao)

        # Se você realmente quer descartar linhas sem ação:
        tabela_lancamentos = tabela_lancamentos.dropna(subset=['Acao'])


        tabela_estorno = tabela_lancamentos[tabela_lancamentos['Acao'] == "ESTORNAR"]
        tabela_despesas_bancarias = tabela_lancamentos[
            tabela_lancamentos['Acao'] == "DESPESAS BANCARIAS"
        ]
        tabela_transferencias_negativo = tabela_lancamentos[
            tabela_lancamentos['Acao'] == "TRANSFERÊNCIA"
        ]
        tabela_rend = tabela_lancamentos[tabela_lancamentos['Acao'] == "RENDIMENTO AUTOMÁTICO"]

        tabela_transferencias_negativo = tabela_transferencias_negativo.sort_values(
            by='Mont.moeda empresa', ascending=True
        )
        tabela_transferencias_negativo = tabela_transferencias_negativo.copy()
        tabela_transferencias_negativo['VALOR A PROCURAR'] = \
            tabela_transferencias_negativo['Mont.moeda empresa'].abs()

        tabela_transferencias_positivo = tabela_transferencias_negativo[
            tabela_transferencias_negativo['Mont.moeda empresa'] > 0
        ]
        tabela_transferencias_positivo = tabela_transferencias_positivo.reset_index(drop=True)
        tabela_transferencias_negativo = tabela_transferencias_negativo[
            tabela_transferencias_negativo['Mont.moeda empresa'] < 0
        ]
        tabela_transferencias_negativo = tabela_transferencias_negativo.reset_index(drop=True)

        def match_and_remove(row, tabela_positivo):
            valor = float(row['VALOR A PROCURAR'])
            empresa = str(row['Empresa']).strip().upper()
            condition = (
                (tabela_positivo['VALOR A PROCURAR'] == valor) &
                (tabela_positivo['Empresa'].str.strip().str.upper() == empresa)
            )
            if not tabela_positivo[condition].empty:
                matched_row = tabela_positivo[condition].iloc[0]
                tabela_positivo.drop(matched_row.name, inplace=True)
                return matched_row['Conta do Razão']
            return None

        tabela_positivo_copy = tabela_transferencias_positivo.copy()
        tabela_transferencias_negativo['Conta do Razão (Match)'] = \
            tabela_transferencias_negativo.apply(
                lambda row: match_and_remove(row, tabela_positivo_copy), axis=1
            )

        tabela_transferencias = tabela_transferencias_negativo.dropna()

        print(tabela_transferencias)
        page.wait_for_timeout(3000)

        # --- ESTORNOS ---
        if len(tabela_estorno) == 0:
            print("Não há documentos para estornar")
        else:
            i = 0
            tentativas = 0
            while i < len(tabela_estorno) and tentativas < 3:
                try:
                    page.goto(SAP_FIORI_URL + "#AccountingDocument-reverseDocument?sap-ui-tech-hint=GUI")

                    frame = page.frame_locator(
                        "#application-AccountingDocument-reverseDocument-iframe"
                    )
                    print(f'Estornando lançamento {i+1} de {len(tabela_estorno)}')
                    # Wait for the form to be ready
                    doc_input = frame.locator("input[title='Documento a ser estornado']")
                    doc_input.wait_for(state="visible", timeout=20000)

                    print(f'{str(tabela_estorno.iloc[i, 3])} - '
                          f'{str(tabela_estorno.iloc[i, 2])}')

                    # Fill reversal form fields
                    doc_input.fill(str(tabela_estorno.iloc[i, 3]))
                    frame.locator("input[title='Empresa']").fill(str(tabela_estorno.iloc[i, 2]))
                    frame.locator("input[title='Exercício']").fill(str(tabela_estorno.iloc[i, 0]))
                    frame.locator(
                        "input[title='Motivo para estorno ou lançamento inverso']"
                    ).fill("01")

                    # Confirm reversal
                    frame.locator("xpath=//div[@id='M0:50::btn[11]']").click()

                    page.wait_for_timeout(1000)

                    frame.locator("input[title='Empresa']").press("Enter")

                    page.wait_for_timeout(2000)
                    i += 1
                    tentativas = 0
                except Exception:
                    print("Erro ao acessar a página de estorno")
                    tentativas += 1

        page.wait_for_timeout(3000)

        # --- DESPESAS BANCÁRIAS ---
        if len(tabela_despesas_bancarias) == 0:
            print("Não há documentos de despesas bancárias para processar")
            print(tabela_despesas_bancarias.to_string())
        else:
            print(len(tabela_despesas_bancarias))
            before = len(context.pages)
            page.goto(SAP_FIORI_URL + "#AccountingDocument-postGLDocument", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            pages = context.pages
            
            if len(pages) > before:
                page = pages[-1]  # use a nova aba daqui em diante
                page.bring_to_front()


            for w in range(len(tabela_despesas_bancarias)):
                print(f'Lançando despesas bancárias {w+1} de {len(tabela_despesas_bancarias)}')
                
                continuar = True
                while continuar:
                    continuar = False
                    
                    arquivo_log = logs_diretorio / \
                        f'{tabela_despesas_bancarias.iloc[w, 0].strftime("%d.%m.%Y")}.txt'
                    registrolog = (f"{tabela_despesas_bancarias.iloc[w, 2]}"
                                   f"{tabela_despesas_bancarias.iloc[w, 3]}")
                    
                    if Path(arquivo_log).exists():
                        with open(arquivo_log, 'r', encoding='utf-8') as file:
                            linhas = [linha.strip() for linha in file.readlines()]
                    else:
                        linhas = []

                    if registrolog not in linhas:
                        with open(arquivo_log, 'a', encoding='utf-8') as file:
                            file.write(f"{registrolog}\n")
                            print(f'Processando {registrolog}')
                    else:
                        print(f'{registrolog} já processado, pulando...')
                        break
                    
                    try:
                        preencher_lancamento_gl(
                            page,
                            tabela_despesas_bancarias.iloc[w, 0].strftime("%d.%m.%Y"),
                            tabela_despesas_bancarias.iloc[w, 2],
                            'DESPESAS',
                            'BANCÁRIAS',
                            tabela_despesas_bancarias.iloc[w, 4],
                            GL_BANK_EXPENSE_DEBIT,
                            tabela_despesas_bancarias.iloc[w, 5],
                            'despesas'
                        )
                    except Exception:
                        continuar = True

                    page.wait_for_timeout(2000)

            print("Processo de lançamentos de despesas bancárias concluído com sucesso")

        # =============================================================================
        # Processamento principal
        # =============================================================================
        if len(tabela_rend) == 0:
            print("Não há documentos de rendimento automático para processar")
        else:
            print(len(tabela_rend))
            before = len(context.pages)
            page.goto(SAP_FIORI_URL + "#AccountingDocument-postGLDocument", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            pages = context.pages
            
            if len(pages) > before:
                page = pages[-1]  # use a nova aba daqui em diante
                page.bring_to_front()

            for q in range(len(tabela_rend)):
                continuar = True
                while continuar:
                    continuar = False

                    arquivo_log = logs_diretorio / f'{tabela_rend.iloc[q, 0].strftime("%d.%m.%Y")}.txt'
                    registrolog = f"{tabela_rend.iloc[q, 2]}{tabela_rend.iloc[q, 3]}"

                    if Path(arquivo_log).exists():
                        with open(arquivo_log, 'r', encoding='utf-8') as file:
                            linhas = [linha.strip() for linha in file.readlines()]
                    else:
                        linhas = []

                    if registrolog not in linhas:
                        with open(arquivo_log, 'a', encoding='utf-8') as file:
                            file.write(f"{registrolog}\n")
                    else:
                        continue

                    print(f'Processando {q+1} de {len(tabela_rend)}')

                    try:
                        preencher_lancamento_gl(
                            page,
                            tabela_rend.iloc[q, 0].strftime("%d.%m.%Y"),
                            tabela_rend.iloc[q, 2],
                            'RENDIMENTO',
                            'AUTOMATICO',
                            GL_AUTO_INCOME_CREDIT,
                            tabela_rend.iloc[q, 4],
                            tabela_rend.iloc[q, 5],
                            'rendimento'
                        )
                    except Exception as e:
                        print(f"Erro no lançamento {q+1}: {e}. Tentando novamente...")
                        continuar = True

                    page.wait_for_timeout(2000)

            print("Processo de lançamentos de RENDIMENTO AUTOMATICO concluído com sucesso")

        # --- TRANSFERÊNCIAS ---
        if len(tabela_transferencias) == 0:
            print("Não há documentos de transferência para processar")
            
        else:
            print(tabela_transferencias.to_string())
            
            before = len(context.pages)
            page.goto(SAP_FIORI_URL + "#AccountingDocument-postGLDocument", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            pages = context.pages
            
            if len(pages) > before:
                page = pages[-1]  # use a nova aba daqui em diante
                page.bring_to_front()

            for z in range(len(tabela_transferencias)):
                continuar = True
                while continuar:
                    continuar = False
                    
                    arquivo_log = logs_diretorio / \
                        f'{tabela_transferencias.iloc[z, 0].strftime("%d.%m.%Y")}.txt'
                    registrolog = (f"{tabela_transferencias.iloc[z, 2]}"
                                   f"{tabela_transferencias.iloc[z, 3]}")

                    if Path(arquivo_log).exists():
                        with open(arquivo_log, 'r', encoding='utf-8') as file:
                            linhas = [linha.strip() for linha in file.readlines()]
                    else:
                        linhas = []

                    if registrolog not in linhas:
                        with open(arquivo_log, 'a', encoding='utf-8') as file:
                            file.write(f"{registrolog}\n")
                    else:
                        continue
                    print(f'Lançando transferência {z+1} de {len(tabela_transferencias)}')
                    try:
                        preencher_lancamento_gl(
                            page,
                            tabela_transferencias.iloc[z, 0].strftime("%d.%m.%Y"),
                            tabela_transferencias.iloc[z, 2],
                            'TRANSF',
                            'ENTRE CONTAS',
                            tabela_transferencias.iloc[z, 9],
                            tabela_transferencias.iloc[z, 4],
                            tabela_transferencias.iloc[z, 5],
                            'transferência'
                        )
                    except Exception:
                        continuar = True

                    page.wait_for_timeout(2000)

            print("Processo de lançamentos de transferências concluído com sucesso")

        context.storage_state(path=str(AUTH_STATE_FILE))
        browser.close()

    except Exception as e:
        print(f'Erro: {e}')
        if browser:
            try:
                browser.close()
            except Exception:
                pass


# --- Worker thread: runs automation in background ---
def run_automation(selections, msg_queue, wait_event):
    original_stdout = sys.stdout
    sys.stdout = QueueWriter(msg_queue)

    try:
        print('Iniciando Script')
        
    
        start = timer()

        # Re-read ultima_verificacao from the updated status.txt
        with open(pasta_base, "r") as file:
            ts_str = file.readline().strip()
            try:
                uv = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S.%f")
            except ValueError:
                uv = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")

        with sync_playwright() as pw:
            # Phase 1: Busca de Arquivos
            if selections.get("procurar"):
                msg_queue.put((MSG_PHASE, {"phase": 0, "status": "active"}))
                procurar_arquivos(
                    selections.get("empresas", DEFAULT_EMPRESAS),
                    uv
                )
                msg_queue.put((MSG_PHASE, {"phase": 0, "status": "done",
                               "summary": f"{n_arquivos_processados} encontrados"}))
            else:
                msg_queue.put((MSG_PHASE, {"phase": 0, "status": "skipped"}))

            # Phase 2: Upload de Arquivos
            if selections.get("subir"):
                msg_queue.put((MSG_PHASE, {"phase": 1, "status": "active"}))
                subir_arquivos_sap(
                    pw,
                    selections.get("headless", False),
                    selections.get("credentials")
                )
                msg_queue.put((MSG_PHASE, {"phase": 1, "status": "done"}))
            else:
                msg_queue.put((MSG_PHASE, {"phase": 1, "status": "skipped"}))

            # Wait between upload and accounting if both selected
            if selections.get("subir") and selections.get("excluir"):
                msg_queue.put((MSG_WAIT, {"text": "Aguardando processamento SAP..."}))
                wait_event.wait()
                wait_event.clear()

            # Phase 3: Lançamentos Contábeis
            if selections.get("excluir"):
                msg_queue.put((MSG_PHASE, {"phase": 2, "status": "active"}))
                excluir_apl_res_aut(
                    pw,
                    selections.get("headless", False),
                    selections.get("credentials")
                )
                msg_queue.put((MSG_PHASE, {"phase": 2, "status": "done"}))
            else:
                msg_queue.put((MSG_PHASE, {"phase": 2, "status": "skipped"}))



        end = timer()
        tempo = end - start
        print(f'O processo levou {tempo:.2f} segundos')
        print(f'{n_arquivos_processados} processados')


        msg_queue.put((MSG_DONE, {"success": True}))

    except Exception as e:
        print(f'Erro fatal: {e}')
        msg_queue.put((MSG_DONE, {"success": False, "error": str(e)}))

    finally:
        sys.stdout = original_stdout


# --- Tkinter GUI ---
def mostrar_menu():
    config = load_config()
    entry_email = None
    entry_password = None
    excel_file_path = Path.cwd() / "Documentos contábeis.xlsx"
    if excel_file_path.exists():
        excel_file_path.unlink()

    # --- Settings panel callbacks ---
    def on_executar():
        nonlocal entry_email, entry_password
        ts_str = entry_timestamp.get().strip()
        try:
            datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S.%f")
        except ValueError:
            try:
                datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                messagebox.showerror("Erro", "Formato de data inválido.\nUse: AAAA-MM-DD HH:MM:SS.ffffff\nou: AAAA-MM-DD HH:MM:SS")
                return

        credentials = None
        if not AUTH_STATE_FILE.exists():
            email = entry_email.get().strip() if entry_email else ""
            password = entry_password.get().strip() if entry_password else ""
            if (var_subir.get() or var_excluir.get()) and (not email or not password):
                messagebox.showerror("Erro", "Preencha email e senha para acessar o SAP.")
                return
            credentials = {"email": email, "password": password}

        empresas = list(listbox_empresas.get(0, tk.END))

        config["headless"] = var_headless.get()
        config["empresas"] = empresas
        save_config(config)

        with open(pasta_base, "w") as f:
            f.write(ts_str)

        selections = {
            "executar": True,
            "procurar": var_procurar.get(),
            "subir": var_subir.get(),
            "excluir": var_excluir.get(),
            "headless": var_headless.get(),
            "credentials": credentials,
            "empresas": empresas,
            "timestamp": ts_str,
        }

        # Switch to progress panel
        frame_settings.pack_forget()
        frame_progress.pack(fill="both", expand=True, padx=10, pady=10)
        root.geometry("620x550")
        root.title("Automação SAP Fiori - Execução em andamento")

        # Start worker thread
        worker = threading.Thread(
            target=run_automation,
            args=(selections, msg_queue, wait_event),
            daemon=True
        )
        worker.start()

        # Start polling
        start_time[0] = timer()
        poll_queue()
        update_elapsed()

    def on_cancelar():
        root.destroy()

    def on_adicionar_empresa():
        empresa = entry_nova_empresa.get().strip().upper()
        if empresa and empresa not in listbox_empresas.get(0, tk.END):
            listbox_empresas.insert(tk.END, empresa)
            entry_nova_empresa.delete(0, tk.END)

    def on_remover_empresa():
        selection = listbox_empresas.curselection()
        if selection:
            listbox_empresas.delete(selection[0])

    def on_limpar_sessao():
        if AUTH_STATE_FILE.exists():
            AUTH_STATE_FILE.unlink()
        messagebox.showinfo("Sessão", "Sessão limpa. Preencha as credenciais abaixo.")
        rebuild_credentials_section()

    def rebuild_credentials_section():
        nonlocal entry_email, entry_password
        for widget in frame_auth_content.winfo_children():
            widget.destroy()

        if AUTH_STATE_FILE.exists():
            lbl = ttk.Label(frame_auth_content, text="Sessão salva encontrada",
                            foreground="green", font=("Segoe UI", 9, "bold"))
            lbl.pack(anchor="w", pady=2)
            ttk.Button(frame_auth_content, text="Limpar sessão",
                       command=on_limpar_sessao).pack(anchor="w", pady=2)
            entry_email = None
            entry_password = None
        else:
            ttk.Label(frame_auth_content, text="Email:").pack(anchor="w")
            entry_email = ttk.Entry(frame_auth_content, width=40)
            entry_email.pack(anchor="w", pady=2)
            ttk.Label(frame_auth_content, text="Senha:").pack(anchor="w")
            entry_password = ttk.Entry(frame_auth_content, width=40, show="*")
            entry_password.pack(anchor="w", pady=2)

    # --- Progress panel callbacks ---
    phase_names = [
        "Busca de Arquivos",
        "Upload de Arquivos",
        "Lançamentos Contábeis",
    ]

    def update_phase(phase_idx, status, summary=""):
        if phase_idx < 0 or phase_idx >= len(phase_labels):
            return
        lbl_icon, lbl_text = phase_labels[phase_idx]
        if status == "active":
            lbl_icon.config(text="[>]", foreground="#2196F3")
            lbl_text.config(foreground="#2196F3", font=("Consolas", 10, "bold"))
        elif status == "done":
            icon_text = "[OK]"
            lbl_icon.config(text=icon_text, foreground="#4CAF50")
            text = phase_names[phase_idx]
            if summary:
                text += f"  -  {summary}"
            lbl_text.config(text=text, foreground="#4CAF50", font=("Consolas", 10))
        elif status == "skipped":
            lbl_icon.config(text="[-]", foreground="#9E9E9E")
            lbl_text.config(foreground="#9E9E9E", font=("Consolas", 10))
        elif status == "error":
            lbl_icon.config(text="[!]", foreground="#F44336")
            lbl_text.config(foreground="#F44336", font=("Consolas", 10, "bold"))

    def append_log(text, level=MSG_INFO):
        log_text.config(state="normal")
        color_tag = level
        log_text.insert(tk.END, text + "\n", color_tag)
        log_text.see(tk.END)
        log_text.config(state="disabled")

    def poll_queue():
        try:
            while True:
                msg_type, data = msg_queue.get_nowait()

                if msg_type in (MSG_INFO, MSG_SUCCESS, MSG_WARNING, MSG_ERROR):
                    ts = data.get("timestamp", "")
                    text = data.get("text", "")
                    tag = msg_type.upper()
                    append_log(f"{ts} [{tag}] {text}", msg_type)

                elif msg_type == MSG_PHASE:
                    update_phase(data["phase"], data["status"], data.get("summary", ""))

                elif msg_type == MSG_WAIT:
                    messagebox.showinfo(
                        "Aguardando",
                        "Clique OK quando o SAP terminar o processamento dos arquivos."
                    )
                    wait_event.set()

                elif msg_type == MSG_DONE:
                    progress_bar.stop()
                    if data.get("success"):
                        progress_bar.config(mode="determinate")
                        progress_bar["value"] = 100
                        lbl_status.config(text="Concluído com sucesso", foreground="#4CAF50")
                    else:
                        lbl_status.config(
                            text=f"Erro: {data.get('error', 'desconhecido')}",
                            foreground="#F44336"
                        )
                    btn_fechar.config(state="normal")
                    return  # stop polling

        except Exception:
            pass

        root.after(150, poll_queue)

    def update_elapsed():
        if start_time[0] is not None:
            elapsed = timer() - start_time[0]
            mins = int(elapsed) // 60
            secs = int(elapsed) % 60
            lbl_elapsed.config(text=f"Tempo: {mins:02d}:{secs:02d}")
        if btn_fechar["state"] == "disabled":
            root.after(1000, update_elapsed)

    # --- Shared state ---
    msg_queue = queue_module.Queue()
    wait_event = threading.Event()
    start_time = [None]

    # === BUILD GUI ===
    root = tk.Tk()
    root.title("Automação SAP Fiori")
    root.geometry("520x700")
    root.resizable(False, False)

    # ================= SETTINGS PANEL =================
    frame_settings = ttk.Frame(root)
    frame_settings.pack(fill="both", expand=True)

    ttk.Label(frame_settings, text="Automação de Remessas e Lançamentos",
              font=("Segoe UI", 13, "bold")).pack(pady=(10, 5))

    # --- Operations ---
    frame_ops = ttk.LabelFrame(frame_settings, text="Operações", padding=10)
    frame_ops.pack(fill="x", padx=15, pady=5)

    var_procurar = tk.BooleanVar(value=True)
    var_subir = tk.BooleanVar(value=True)
    var_excluir = tk.BooleanVar(value=True)

    ttk.Checkbutton(frame_ops, text="Procurar Arquivos (buscar novos na rede)",
                    variable=var_procurar).pack(anchor="w")
    ttk.Checkbutton(frame_ops, text="Subir Arquivos SAP (upload para o Fiori)",
                    variable=var_subir).pack(anchor="w")
    ttk.Checkbutton(frame_ops, text="Lançamentos Contábeis (estornos, despesas, transferências)",
                    variable=var_excluir).pack(anchor="w")

    # --- Empresas ---
    frame_empresas = ttk.LabelFrame(frame_settings, text="Empresas", padding=10)
    frame_empresas.pack(fill="x", padx=15, pady=5)

    listbox_empresas = tk.Listbox(frame_empresas, height=5, width=40)
    listbox_empresas.pack(side="left", fill="both", expand=True)
    for emp in config.get("empresas", DEFAULT_EMPRESAS):
        listbox_empresas.insert(tk.END, emp)

    frame_emp_buttons = ttk.Frame(frame_empresas)
    frame_emp_buttons.pack(side="left", padx=(10, 0))

    entry_nova_empresa = ttk.Entry(frame_emp_buttons, width=15)
    entry_nova_empresa.pack(pady=2)
    ttk.Button(frame_emp_buttons, text="Adicionar",
               command=on_adicionar_empresa).pack(fill="x", pady=2)
    ttk.Button(frame_emp_buttons, text="Remover",
               command=on_remover_empresa).pack(fill="x", pady=2)

    # --- Última Verificação ---
    frame_timestamp = ttk.LabelFrame(frame_settings, text="Última Verificação (status.txt)", padding=10)
    frame_timestamp.pack(fill="x", padx=15, pady=5)

    ttk.Label(frame_timestamp,
              text="Arquivos modificados após esta data serão processados:").pack(anchor="w")
    entry_timestamp = ttk.Entry(frame_timestamp, width=40)
    entry_timestamp.insert(0, str(ultima_verificacao))
    entry_timestamp.pack(anchor="w", pady=2)


    # --- Browser mode ---
    frame_browser = ttk.LabelFrame(frame_settings, text="Navegador", padding=10)
    frame_browser.pack(fill="x", padx=15, pady=5)

    var_headless = tk.BooleanVar(value=config.get("headless", False))
    ttk.Checkbutton(frame_browser, text="Modo invisível (headless)",
                    variable=var_headless).pack(anchor="w")

    # --- Authentication ---
    frame_auth = ttk.LabelFrame(frame_settings, text="Autenticação SAP", padding=10)
    frame_auth.pack(fill="x", padx=15, pady=5)

    frame_auth_content = ttk.Frame(frame_auth)
    frame_auth_content.pack(fill="x")
    rebuild_credentials_section()

    # --- Buttons ---
    frame_buttons = ttk.Frame(frame_settings)
    frame_buttons.pack(pady=15)

    ttk.Button(frame_buttons, text="Executar",
               command=on_executar, width=15).pack(side="left", padx=10)
    ttk.Button(frame_buttons, text="Cancelar",
               command=on_cancelar, width=15).pack(side="left", padx=10)

    # ================= PROGRESS PANEL =================
    frame_progress = ttk.Frame(root)
    # (not packed yet — shown after clicking Executar)

    ttk.Label(frame_progress, text="Progresso da Execução",
              font=("Segoe UI", 13, "bold")).pack(pady=(5, 10))

    # Phase indicators
    frame_phases = ttk.LabelFrame(frame_progress, text="Etapas", padding=8)
    frame_phases.pack(fill="x", padx=10, pady=(0, 5))

    phase_labels = []
    for idx, name in enumerate(phase_names):
        row = ttk.Frame(frame_phases)
        row.pack(fill="x", pady=1)
        lbl_icon = tk.Label(row, text="[ ]", font=("Consolas", 10), fg="#9E9E9E", width=4)
        lbl_icon.pack(side="left")
        lbl_text = tk.Label(row, text=name, font=("Consolas", 10), fg="#9E9E9E", anchor="w")
        lbl_text.pack(side="left", padx=(5, 0))
        phase_labels.append((lbl_icon, lbl_text))

    # Log area (dark themed)
    frame_log = ttk.LabelFrame(frame_progress, text="Log", padding=5)
    frame_log.pack(fill="both", expand=True, padx=10, pady=5)

    log_text = tk.Text(frame_log, wrap="word", height=14, bg="#1e1e1e", fg="#d4d4d4",
                       font=("Consolas", 9), state="disabled", relief="flat",
                       insertbackground="#d4d4d4")
    log_scrollbar = ttk.Scrollbar(frame_log, orient="vertical", command=log_text.yview)
    log_text.config(yscrollcommand=log_scrollbar.set)
    log_scrollbar.pack(side="right", fill="y")
    log_text.pack(side="left", fill="both", expand=True)

    # Color tags for log levels
    log_text.tag_config(MSG_INFO, foreground="#9E9E9E")
    log_text.tag_config(MSG_SUCCESS, foreground="#4CAF50")
    log_text.tag_config(MSG_WARNING, foreground="#FF9800")
    log_text.tag_config(MSG_ERROR, foreground="#F44336")

    # Status bar
    frame_status = ttk.Frame(frame_progress)
    frame_status.pack(fill="x", padx=10, pady=(0, 5))

    lbl_status = ttk.Label(frame_status, text="Executando...", font=("Segoe UI", 9))
    lbl_status.pack(side="left")

    lbl_elapsed = ttk.Label(frame_status, text="Tempo: 00:00", font=("Consolas", 9))
    lbl_elapsed.pack(side="right")

    # Progress bar
    progress_bar = ttk.Progressbar(frame_progress, mode="indeterminate", length=400)
    progress_bar.pack(padx=10, pady=5)
    progress_bar.start(15)

    # Fechar button (disabled until done)
    btn_fechar = ttk.Button(frame_progress, text="Fechar", command=root.destroy,
                            width=15, state="disabled")
    btn_fechar.pack(pady=10)

    root.protocol("WM_DELETE_WINDOW", on_cancelar)
    root.mainloop()


# --- Main ---
if __name__ == "__main__":
    prevent_sleep_windows(True) 
    mostrar_menu()
    prevent_sleep_windows(False) 
