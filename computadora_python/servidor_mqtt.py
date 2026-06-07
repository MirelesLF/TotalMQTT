# Practica: Integracion Total MQTT ESP32 Python
#
# Integrantes:
# - LUIS FERNANDO MIRELES RODRIGUEZ (23240002)
# - JOSE RODOLFO LOPEZ TORRES (22240496)
# - VICTOR MANUEL ORTEGA GOMEZ (23240031)
#
# Carrera: Ingenieria en Sistemas Computacionales
# Materia: Sistemas Programables
# Proyecto: Alarma IoT ESP32 MQTT
#
# Objetivo del programa:
# Ejecutar un cliente Python en la computadora para recibir telemetria MQTT
# con timestamp en milisegundos y enviar comandos hacia los actuadores de
# la ESP32 usando los topicos normativos de 4 niveles.
# ======================

import json
import threading
from datetime import datetime

import paho.mqtt.client as mqtt

# CONFIGURACION DEL BROKER
BROKER = "192.168.137.158"
PUERTO = 1883
CLIENTE_ID = "pc_servidor_alarma_iot"

# CONFIGURACION DEL PROYECTO MQTT
# proyecto / tipo_nodo / nombre_modulo / id_dispositivo
PROYECTO = "alarma_iot"
ID_DISPOSITIVO = "01"

TOPIC_TODOS = PROYECTO + "/+/+/+"
TOPIC_COMANDO_LED = PROYECTO + "/comando/led/" + ID_DISPOSITIVO
TOPIC_COMANDO_BUZZER = PROYECTO + "/comando/buzzer/" + ID_DISPOSITIVO
TOPIC_COMANDO_RELEVADOR = PROYECTO + "/comando/relevador/" + ID_DISPOSITIVO
TOPIC_COMANDO_TODOS = PROYECTO + "/comando/todos/" + ID_DISPOSITIVO


def timestamp_ms():
    # Marca de tiempo con milisegundos para evidencias de telemetria
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def on_connect(client, userdata, flags, rc):
    # Callback de conexion: se suscribe al arbol normativo del proyecto
    if rc == 0:
        print("Servidor conectado al broker Mosquitto")
        print("Suscrito a:", TOPIC_TODOS)
        client.subscribe(TOPIC_TODOS)
    else:
        print("Error de conexion MQTT. Codigo:", rc)


def on_message(client, userdata, msg):
    # Callback de recepcion: imprime telemetria y estados con timestamp
    topico = msg.topic
    payload = msg.payload.decode(errors="replace")

    try:
        datos = json.loads(payload)
        contenido = json.dumps(datos, ensure_ascii=False)
    except Exception:
        contenido = payload

    print("[{}] {} -> {}".format(timestamp_ms(), topico, contenido))


def publicar_comando(client, actuador, estado):
    # Publica comandos ON/OFF hacia los actuadores de la ESP32
    actuador = actuador.lower().strip()
    estado = estado.upper().strip()

    if estado not in ("ON", "OFF"):
        print("Estado invalido. Usa ON u OFF")
        return

    topicos = {
        "led": TOPIC_COMANDO_LED,
        "buzzer": TOPIC_COMANDO_BUZZER,
        "relevador": TOPIC_COMANDO_RELEVADOR,
        "todos": TOPIC_COMANDO_TODOS
    }

    if actuador not in topicos:
        print("Actuador invalido. Usa: led, buzzer, relevador o todos")
        return

    client.publish(topicos[actuador], estado)
    print("[{}] COMANDO ENVIADO {} -> {}".format(timestamp_ms(), topicos[actuador], estado))


def consola_comandos(client):
    # Consola simple para probar control remoto de la ESP32
    print("\nComandos disponibles:")
    print("  led on       | led off")
    print("  buzzer on    | buzzer off")
    print("  relevador on | relevador off")
    print("  todos on     | todos off")
    print("  salir")

    while True:
        entrada = input("> ").strip().lower()

        if entrada == "salir":
            client.disconnect()
            break

        partes = entrada.split()
        if len(partes) != 2:
            print("Formato: actuador on/off")
            continue

        publicar_comando(client, partes[0], partes[1])


# CONFIGURACION INICIAL
client = mqtt.Client(client_id=CLIENTE_ID)
client.on_connect = on_connect
client.on_message = on_message

print("Conectando a Mosquitto en", BROKER)
client.connect(BROKER, PUERTO, 60)

# PROCESAMIENTO Y SALIDA
hilo = threading.Thread(target=consola_comandos, args=(client,), daemon=True)
hilo.start()

client.loop_forever()
