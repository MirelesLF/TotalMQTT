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
# Conectar la ESP32 a WiFi y Mosquitto para publicar telemetria de todos
# los sensores, publicar el estado de los actuadores y recibir comandos
# MQTT.
# ======================

from hal_sensores_actuadores import GestorSensores, GestorActuadores
from umqtt.simple import MQTTClient
import network
import time

try:
    import ujson as json
except Exception:
    import json

# CONFIGURACION DE RED
WIFI_SSID = "iPhone de Fernando"
WIFI_PASS = "Hola781j"
MQTT_BROKER = "192.168.137.158"
MQTT_PORT = 1883
CLIENTE_ID = "esp32_alarma_iot_01"

# CONFIGURACION DEL PROYECTO MQTT
# proyecto / tipo_nodo / nombre_modulo / id_dispositivo
PROYECTO = "alarma_iot"
ID_DISPOSITIVO = "01"

# Topicos de sensores
TOPIC_SENSOR_ULTRASONICO = PROYECTO + "/sensor/ultrasonico/" + ID_DISPOSITIVO
TOPIC_SENSOR_DHT11 = PROYECTO + "/sensor/dht11/" + ID_DISPOSITIVO
TOPIC_SENSOR_LDR = PROYECTO + "/sensor/ldr/" + ID_DISPOSITIVO

# Topicos de estado operativo de actuadores
TOPIC_ACTUADOR_LED = PROYECTO + "/actuador/led/" + ID_DISPOSITIVO
TOPIC_ACTUADOR_BUZZER = PROYECTO + "/actuador/buzzer/" + ID_DISPOSITIVO
TOPIC_ACTUADOR_RELEVADOR = PROYECTO + "/actuador/relevador/" + ID_DISPOSITIVO

# Topicos de comandos remotos hacia actuadores
TOPIC_COMANDO_LED = PROYECTO + "/comando/led/" + ID_DISPOSITIVO
TOPIC_COMANDO_BUZZER = PROYECTO + "/comando/buzzer/" + ID_DISPOSITIVO
TOPIC_COMANDO_RELEVADOR = PROYECTO + "/comando/relevador/" + ID_DISPOSITIVO
TOPIC_COMANDO_TODOS = PROYECTO + "/comando/todos/" + ID_DISPOSITIVO

# CONFIGURACION DE LA ALARMA
UMBRAL_DISTANCIA_CM = 15.0
UMBRAL_LUZ_PORCENTAJE = 95.0
CONFIRMACIONES_REQUERIDAS = 3
TIEMPO_PUBLICACION_MS = 1000

# OBJETOS DE LA HAL
sensores = GestorSensores()
actuadores = GestorActuadores()

# VARIABLES DE ESTADO
contador_deteccion = 0
causa_alerta = "Ninguna"
modo_manual_led = False
modo_manual_buzzer = False
modo_manual_relevador = False
ultima_publicacion = time.ticks_ms()


def texto_estado(estado):
    if estado:
        return "ON"
    return "OFF"


def publicar_json(cliente, topico, datos):
    # Publica diccionarios como JSON en el topico normativo
    cliente.publish(topico.encode(), json.dumps(datos).encode())


def conectar_wifi():
    # Conecta la ESP32 a la red WiFi configurada
    red = network.WLAN(network.STA_IF)
    red.active(True)
    red.connect(WIFI_SSID, WIFI_PASS)

    print("Conectando a WiFi", end="")
    while not red.isconnected():
        print(".", end="")
        time.sleep_ms(500)

    print("\nWiFi conectado")
    print("IP ESP32:", red.ifconfig()[0])


def aplicar_comando(actuador, encender):
    # La logica MQTT invoca solamente funciones de la HAL
    global modo_manual_led, modo_manual_buzzer, modo_manual_relevador

    if actuador == "led":
        actuadores.controlar_alerta_visual(encender)
        modo_manual_led = encender

    elif actuador == "buzzer":
        actuadores.accionar_alarma_sonora(encender)
        modo_manual_buzzer = encender

    elif actuador == "relevador":
        actuadores.controlar_relevador(encender)
        modo_manual_relevador = encender

    elif actuador == "todos":
        actuadores.controlar_alerta_visual(encender)
        actuadores.accionar_alarma_sonora(encender)
        actuadores.controlar_relevador(encender)
        modo_manual_led = encender
        modo_manual_buzzer = encender
        modo_manual_relevador = encender


def callback_recepcion(topico, mensaje):
    # Callback MQTT: recibe comandos y los traduce a llamadas seguras de la HAL
    topico_txt = topico.decode()
    mensaje_txt = mensaje.decode().strip().upper()

    print("[COMANDO MQTT]", topico_txt, "->", mensaje_txt)

    if mensaje_txt == "ON":
        encender = True
    elif mensaje_txt == "OFF":
        encender = False
    else:
        print("Comando ignorado. Usa ON u OFF")
        return

    if topico_txt == TOPIC_COMANDO_LED:
        aplicar_comando("led", encender)
    elif topico_txt == TOPIC_COMANDO_BUZZER:
        aplicar_comando("buzzer", encender)
    elif topico_txt == TOPIC_COMANDO_RELEVADOR:
        aplicar_comando("relevador", encender)
    elif topico_txt == TOPIC_COMANDO_TODOS:
        aplicar_comando("todos", encender)


def conectar_mqtt():
    # Configura conexion MQTT y suscripcion a todos los comandos del dispositivo
    cliente = MQTTClient(CLIENTE_ID, MQTT_BROKER, port=MQTT_PORT)
    cliente.set_callback(callback_recepcion)
    cliente.connect()

    cliente.subscribe(TOPIC_COMANDO_LED.encode())
    cliente.subscribe(TOPIC_COMANDO_BUZZER.encode())
    cliente.subscribe(TOPIC_COMANDO_RELEVADOR.encode())
    cliente.subscribe(TOPIC_COMANDO_TODOS.encode())

    print("MQTT conectado a Mosquitto")
    print("Suscrito a comandos:")
    print("-", TOPIC_COMANDO_LED)
    print("-", TOPIC_COMANDO_BUZZER)
    print("-", TOPIC_COMANDO_RELEVADOR)
    print("-", TOPIC_COMANDO_TODOS)

    return cliente


def evaluar_alarma(datos):
    # Evalua los sensores y activa la alarma automatica cuando hay peligro confirmado
    global contador_deteccion, causa_alerta

    distancia = datos["distancia_cm"]
    luz = datos["luz_porcentaje"]

    detecta_ultrasonico = 2.0 < distancia < UMBRAL_DISTANCIA_CM
    detecta_ldr = luz > UMBRAL_LUZ_PORCENTAJE

    if detecta_ultrasonico or detecta_ldr:
        contador_deteccion += 1

        if detecta_ultrasonico and detecta_ldr:
            causa_alerta = "DISTANCIA Y LUZ"
        elif detecta_ultrasonico:
            causa_alerta = "SENSOR ULTRASONICO"
        else:
            causa_alerta = "SENSOR LDR"
    else:
        contador_deteccion = 0
        causa_alerta = "Ninguna"

    peligro_confirmado = contador_deteccion >= CONFIRMACIONES_REQUERIDAS

    if peligro_confirmado:
        actuadores.controlar_alerta_visual(True)
        actuadores.accionar_alarma_sonora(True)
        print("ALERTA CONFIRMADA POR:", causa_alerta)

    elif contador_deteccion == 0:
        # Respeta comandos manuales recibidos por MQTT
        if not modo_manual_led:
            actuadores.controlar_alerta_visual(False)
        if not modo_manual_buzzer:
            actuadores.accionar_alarma_sonora(False)
        if not modo_manual_relevador:
            actuadores.controlar_relevador(False)

    return peligro_confirmado


def publicar_telemetria(cliente, datos, peligro_confirmado):
    # Publica sensores y actuadores usando topicos de 4 niveles
    estados = actuadores.obtener_estados()
    ahora_ms = time.ticks_ms()

    publicar_json(cliente, TOPIC_SENSOR_ULTRASONICO, {
        "distancia_cm": round(datos["distancia_cm"], 1),
        "peligro": peligro_confirmado,
        "causa": causa_alerta,
        "ts_ms": ahora_ms
    })

    publicar_json(cliente, TOPIC_SENSOR_DHT11, {
        "temperatura_c": datos["temperatura_c"],
        "humedad_porcentaje": datos["humedad_porcentaje"],
        "ts_ms": ahora_ms
    })

    publicar_json(cliente, TOPIC_SENSOR_LDR, {
        "luz_porcentaje": round(datos["luz_porcentaje"], 1),
        "peligro": peligro_confirmado,
        "causa": causa_alerta,
        "ts_ms": ahora_ms
    })

    publicar_json(cliente, TOPIC_ACTUADOR_LED, {
        "estado": texto_estado(estados["led"]),
        "modo_manual": modo_manual_led,
        "ts_ms": ahora_ms
    })

    publicar_json(cliente, TOPIC_ACTUADOR_BUZZER, {
        "estado": texto_estado(estados["buzzer"]),
        "modo_manual": modo_manual_buzzer,
        "ts_ms": ahora_ms
    })

    publicar_json(cliente, TOPIC_ACTUADOR_RELEVADOR, {
        "estado": texto_estado(estados["relevador"]),
        "modo_manual": modo_manual_relevador,
        "ts_ms": ahora_ms
    })

    print("Telemetria publicada en topicos normativos")


# CONFIGURACION INICIAL
actuadores.estado_seguro()
conectar_wifi()
cliente_mqtt = conectar_mqtt()
print("Sistema de alarma IoT en ejecucion")

# PROCESAMIENTO Y SALIDA
while True:
    try:
        # Revisa comandos entrantes sin detener el monitoreo de sensores
        cliente_mqtt.check_msg()

        datos_sensores = sensores.obtener_resumen_sensores()
        peligro = evaluar_alarma(datos_sensores)

        if time.ticks_diff(time.ticks_ms(), ultima_publicacion) >= TIEMPO_PUBLICACION_MS:
            publicar_telemetria(cliente_mqtt, datos_sensores, peligro)
            ultima_publicacion = time.ticks_ms()

        time.sleep_ms(100)

    except KeyboardInterrupt:
        print("Apagando alarma IoT")
        actuadores.estado_seguro()
        break

    except Exception as error:
        print("Error en ciclo principal:", error)
        time.sleep_ms(1000)
