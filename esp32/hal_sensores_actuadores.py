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
# Concentrar todo el acceso fisico a sensores y actuadores de la alarma IoT.
# Este archivo funciona como HAL, por lo tanto aqui se configuran pines,
# lecturas analogicas/digitales y salidas. La logica MQTT no debe controlar
# hardware directamente; debe llamar los metodos de estas clases.
# ======================

from machine import Pin, ADC, PWM, time_pulse_us
import dht
import time

# CONFIGURACION DE PINES
PIN_LDR = 34
PIN_DHT = 4
PIN_TRIG = 5
PIN_ECHO = 18
PIN_LED_ALERTA = 2
PIN_BUZZER = 21
PIN_RELEVADOR = 19

# CONFIGURACION DE SENSORES
MUESTRAS_LDR = 5
MUESTRAS_ULTRASONICO = 3
TIEMPO_ECO_US = 30000


class GestorSensores:
    def __init__(self):
        # Sensor LDR: lectura analogica de luz ambiental
        self.sensor_luz = ADC(Pin(PIN_LDR))
        self.sensor_luz.atten(ADC.ATTN_11DB)

        # Sensor DHT11: temperatura y humedad
        self.sensor_dht = dht.DHT11(Pin(PIN_DHT))

        # Sensor ultrasonico HC-SR04
        self.pin_trigger = Pin(PIN_TRIG, Pin.OUT)
        self.pin_echo = Pin(PIN_ECHO, Pin.IN)
        self.pin_trigger.value(0)

    def leer_luz_estabilizada(self):
        # Promedia varias lecturas para reducir ruido del LDR
        suma = 0
        for _ in range(MUESTRAS_LDR):
            suma += self.sensor_luz.read()
            time.sleep_ms(10)

        promedio = suma / MUESTRAS_LDR
        porcentaje = (promedio / 4095) * 100
        return porcentaje

    def leer_clima(self):
        # Lee temperatura y humedad del DHT11 con proteccion de error
        try:
            self.sensor_dht.measure()
            temperatura = self.sensor_dht.temperature()
            humedad = self.sensor_dht.humidity()
            return temperatura, humedad
        except Exception:
            return 0, 0

    def leer_distancia_cm(self):
        # Lee distancia del ultrasonico y promedia muestras validas
        muestras = []

        for _ in range(MUESTRAS_ULTRASONICO):
            self.pin_trigger.value(0)
            time.sleep_us(2)
            self.pin_trigger.value(1)
            time.sleep_us(10)
            self.pin_trigger.value(0)

            try:
                duracion = time_pulse_us(self.pin_echo, 1, TIEMPO_ECO_US)
            except Exception:
                duracion = -1

            if duracion > 0:
                distancia = (duracion * 0.0343) / 2
                muestras.append(distancia)

            time.sleep_ms(10)

        if not muestras:
            return -1

        return sum(muestras) / len(muestras)

    def obtener_resumen_sensores(self):
        # Entrega todos los datos fisicos en un diccionario para la capa MQTT
        temperatura, humedad = self.leer_clima()

        return {
            "luz_porcentaje": self.leer_luz_estabilizada(),
            "temperatura_c": temperatura,
            "humedad_porcentaje": humedad,
            "distancia_cm": self.leer_distancia_cm()
        }


class GestorActuadores:
    def __init__(self):
        # LED de alerta visual con PWM
        self.led_alerta = PWM(Pin(PIN_LED_ALERTA), freq=1000)
        self.led_alerta.duty(0)

        # Zumbador de alerta sonora
        self.buzzer = Pin(PIN_BUZZER, Pin.OUT)
        self.buzzer.value(0)

        # Relevador de potencia
        self.relevador = Pin(PIN_RELEVADOR, Pin.OUT)
        self.relevador.value(0)

        # Estados internos para reportarlos por MQTT
        self.estado_led = False
        self.estado_buzzer = False
        self.estado_relevador = False

    def controlar_alerta_visual(self, activar):
        # Controla el LED sin exponer el pin a la capa MQTT
        self.estado_led = bool(activar)

        if self.estado_led:
            self.led_alerta.duty(1023)
        else:
            self.led_alerta.duty(0)

    def accionar_alarma_sonora(self, activar):
        # Controla el buzzer sin exponer el pin a la capa MQTT
        self.estado_buzzer = bool(activar)

        if self.estado_buzzer:
            self.buzzer.value(1)
        else:
            self.buzzer.value(0)

    def controlar_relevador(self, encender):
        # Controla el relevador sin exponer el pin a la capa MQTT
        self.estado_relevador = bool(encender)

        if self.estado_relevador:
            self.relevador.value(1)
        else:
            self.relevador.value(0)

    def estado_seguro(self):
        # Apaga todos los actuadores al iniciar o al detener el sistema
        self.controlar_alerta_visual(False)
        self.accionar_alarma_sonora(False)
        self.controlar_relevador(False)

    def obtener_estados(self):
        # Devuelve el estado operativo de todos los actuadores
        return {
            "led": self.estado_led,
            "buzzer": self.estado_buzzer,
            "relevador": self.estado_relevador
        }
