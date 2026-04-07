# SISTEMA DE CONTROLE DE ACESSO - RFID RASP
# FEITO POR: PEDRO H. PIOVEZAN, HENRIQUE P. AGOSTINETO, STEFANO A. MOSSI
# HARDWARE ARCHITECTURE - CIENCIA DA COMPUTACAO - ATITUS EDUCACAO

import time
import signal
import sys
from datetime import datetime, date

from gpiozero import LED
from mfrc522 import SimpleMFRC522

LED_VERDE    = LED(3) # permite o acesso
LED_VERMELHO = LED(4) # recusa o acsso  

# banco de dados teste dos colaboradores
COLABORADORES = {
    703950507954: {"nome": "Pedro Piovezan",  "autorizado": True},
    495386295944: {"nome": "Henrique Pombo",  "autorizado": False},
}

# variaveis principal de estado
# toggle de estado de presença (true está dentro da sala e false fora da sala)
estado_presenca = {}
# armazena datetime de entrada e remove ao sair
horario_entrada = {}
# conta o tempo que colaborador esta na sala
tempo_total_dia = {}
# conta quantas entradas o colabortador registrou
primeiro_acesso_hoje = {}
# conta as tentativas nao autorizadas de acesso do id
tentativas_nao_autorizadas = {}
# conta as tentativas de invasao (tags desconhecidas)
tentativas_invasao = 0
# guarda a data de hoje para nao dar problema
data_referencia = date.today()

# funcoes primarias
def piscar_led(led, vezes: int = 10, intervalo: float = 0.2) -> None:
    
    for _ in range(vezes):
        led.on()
        time.sleep(intervalo)
        led.off()
        time.sleep(intervalo)

def acionar_led(led, duracao: float = 5.0) -> None:
    led.on()
    time.sleep(duracao)
    led.off()

def registrar_entrada(uid: int) -> None:
    horario_entrada[uid] = datetime.now()
    estado_presenca[uid] = True

def registrar_saida(uid: int) -> None:
    if uid in horario_entrada:
        duracao_sessao = (datetime.now() - horario_entrada[uid]).total_seconds()
        tempo_total_dia[uid] = tempo_total_dia.get(uid, 0.0) + duracao_sessao
        del horario_entrada[uid] 

    estado_presenca[uid] = False

def formatar_tempo(segundos: float) -> str:
    horas   = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs    = int(segundos % 60)
    return f"{horas:02d}h {minutos:02d}m {segs:02d}s"

def verificar_virada_de_dia() -> None:

    global data_referencia

    hoje = date.today()
    if hoje != data_referencia:
        print("\n[SISTEMA] Novo dia detectado. Reiniciando controles diarios.")

        for uid in list(horario_entrada.keys()):
            registrar_saida(uid)

        data_referencia = hoje
        primeiro_acesso_hoje.clear()

# relatorio de acessos
def exibir_relatorio() -> None:

    # tira todas as sessoes em aberto
    for uid in list(horario_entrada.keys()):
        registrar_saida(uid)

    separador = "=" * 52

    # cabecalho
    print("\n" + separador)
    print("        RELATORIO FINAL - CONTROLE DE ACESSO")
    print(separador)
    print(f"  Data: {date.today().strftime('%d/%m/%Y')}")

    # 1 -quanto tempo o colaborador ficou
    print("\n  [1] Tempo de permanencia na sala")
    print("  " + "-" * 48)

    colaboradores_com_tempo = [
        uid for uid, dados in COLABORADORES.items()
        if dados["autorizado"] and uid in tempo_total_dia
    ]

    if colaboradores_com_tempo:
        for uid in colaboradores_com_tempo:
            nome  = COLABORADORES[uid]["nome"]
            tempo = formatar_tempo(tempo_total_dia[uid])
            print(f"    {nome:<25} {tempo}")
    else:
        print("    Nenhum colaborador autorizado registrou tempo hoje.")

    # 2 -  quantos acessos nao autorizados teve
    print("\n  [2] Tentativas de acesso nao autorizado (colaboradores conhecidos)")
    print("  " + "-" * 48)

    if tentativas_nao_autorizadas:
        for uid, qtd in tentativas_nao_autorizadas.items():
            nome = COLABORADORES[uid]["nome"]
            plural = "tentativa" if qtd == 1 else "tentativas"
            print(f"    {nome:<25} {qtd} {plural}")
    else:
        print("    Nenhuma tentativa de acesso nao autorizado registrada.")

    # 3 - invasoes registradas
    print("\n  [3] Tentativas de invasao (tag desconhecida)")
    print("  " + "-" * 48)
    plural = "tentativa" if tentativas_invasao == 1 else "tentativas"
    print(f"    Total: {tentativas_invasao} {plural}")
    print("\n" + separador)
    print("  Programa encerrado com sucesso.")
    print(separador + "\n")


# tratando o encerramento (control c)
def encerrar_programa(sig, frame) -> None:
    # desliga todos os leds
    LED_VERDE.off()
    LED_VERMELHO.off()
    exibir_relatorio()
    sys.exit(0)

# registra handlre
signal.signal(signal.SIGINT, encerrar_programa)


# funcao main
def main() -> None:
    # loop do sistema principal
    # autorizado = entrada e saída com led verde (5s)
    # negado = nega com led vermelho (5s)
    # desconhecida = invasao!!! led vermelho (10s)
    global tentativas_invasao

    # bota o mfrc522 via spi
    leitor = SimpleMFRC522()

    print("=" * 52)
    print("  Sistema de Controle de Acesso RFID Iniciado")
    print("=" * 52)
    print("  Aproxime o cracha do leitor RFID.")
    print("  Pressione Ctrl+C para encerrar e ver o relatorio.\n")

    while True:
        try:
            verificar_virada_de_dia()

            uid, _ = leitor.read_no_block()

            if uid is None:
                time.sleep(0.2)
                continue

            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"\n[{timestamp}] Tag detectada.")

            # alternativa 1 - ID não está nos colaboradores
            if uid not in COLABORADORES:
                tentativas_invasao += 1
                print("Identificacao nao encontrada!")
                print(f"  >> Possivel tentativa de invasao!!!! (Acumulado: {tentativas_invasao})")
                piscar_led(LED_VERMELHO, vezes=10, intervalo=0.2)
                time.sleep(0.5)  # pequena pausa antes de aceitar nova leitura
                continue

            colaborador = COLABORADORES[uid]
            nome        = colaborador["nome"]
            autorizado  = colaborador["autorizado"]

            # alternativa 2 - ID está nos coloaboradores e teve ACESSO AUTORIZADO
            if autorizado:
                dentro = estado_presenca.get(uid, False)

                if dentro:
                    registrar_saida(uid)
                    total_acumulado = formatar_tempo(tempo_total_dia.get(uid, 0))
                    print(f"Ate logo, {nome}!")
                    print(f"  Tempo acumulado hoje: {total_acumulado}")
                    acionar_led(LED_VERDE, duracao=2)

                else:
                    registrar_entrada(uid)

                    if uid not in primeiro_acesso_hoje:
                        primeiro_acesso_hoje[uid] = True
                        print(f"Bem-vindo, {nome}!")
                    else:
                        print(f"Bem-vindo de volta, {nome}!")

                    acionar_led(LED_VERDE, duracao=5)

            # alternativa 3 - ID esta nos colaboradores e ACESSO NEGADO
            else:
                tentativas_nao_autorizadas[uid] = (
                    tentativas_nao_autorizadas.get(uid, 0) + 1
                )
                print(f"Voce nao tem acesso a este projeto, {nome}.")
                print(
                    f"  Tentativas deste colaborador: "
                    f"{tentativas_nao_autorizadas[uid]}"
                )
                acionar_led(LED_VERMELHO, duracao=5)

        except Exception as erro:
            print(f"[ERRO] Falha na leitura do leitor RFID: {erro}")
            time.sleep(0.5)

# p
if __name__ == "__main__":
    main()