"""Encuentra el tempo de una canción y dónde empieza su compás 1.

Se hace en cuatro pasos:

1. El pulso aproximado: cada cuánto se repiten los golpes en trozos de unos segundos.
2. El pulso exacto: el que hace coincidir los golpes de la canción entera.
3. Si ese tempo sirve para toda la canción. Si se va adelantando o atrasando, no se propone.
4. Dónde cae el pulso y cuál es el primero del compás: donde entran el bajo y los acordes.
"""

import wave
from pathlib import Path

import numpy as np

from tubos.audio.ataques import POR_SEGUNDO, Ataques, leer_mono, medir_ataques
from tubos.contratos import Deteccion, Ritmo
from tubos.musica.compases import TipoCompas
from tubos.musica.tempo import TICKS_POR_NEGRA
from tubos.trabajos.contexto import ContextoTrabajo

SEGUNDOS_MINIMOS = 8
_TEMPO_MINIMO, _TEMPO_MAXIMO = 50, 210
_TEMPO_CORRIENTE = 115
_OCTAVAS_CORRIENTES = 0.9
_TROZO = 12 * POR_SEGUNDO
_CLARIDAD_MINIMA = 0.1
_DESVIO_MAXIMO = 0.05
_PARECIDO_MINIMO = 0.4
_CASILLAS = 96
"""En cuántas partes se divide un pulso al poner todos uno encima de otro."""
_FIRMEZA_MINIMA = 0.33
"""Lo claro que está el pulso por la parte de la canción que encaja. Con tempo fijo sale más de
0,4, y con uno que respira un 3 %, menos de 0,3."""


def detectar_ritmo(
    contexto: ContextoTrabajo, canonico: Path, compas: TipoCompas
) -> tuple[Ritmo | None, Deteccion]:
    """El compás lo dice el usuario: del audio solo salen los pulsos."""
    contexto.avanzar(0, "Buscando el ritmo")
    ataques = medir_ataques(contexto, canonico)
    if ataques.segundos < SEGUNDOS_MINIMOS:
        return None, Deteccion.SIN_PULSO
    contexto.avanzar(0.7, "Buscando el ritmo")
    periodo, claridad = _buscar_periodo(ataques.todos)
    if claridad < _CLARIDAD_MINIMA:
        return None, Deteccion.SIN_PULSO
    periodo = _afinar(ataques.todos, periodo)
    periodo, margen, encaja = _seguir(ataques.todos, periodo)
    if claridad * encaja < _FIRMEZA_MINIMA:
        return None, Deteccion.VARIABLE
    contexto.avanzar(0.8, "Buscando el ritmo")
    primero = _buscar_primer_pulso(contexto, canonico, ataques, periodo, compas.pulsos)
    instantes = ataques.instante(np.arange(primero, len(ataques.todos), periodo))
    segundos = periodo / POR_SEGUNDO
    compas_1 = _buscar_compas_1(contexto, canonico, ataques, instantes, segundos, compas.pulsos)
    return (
        Ritmo(
            negras_por_minuto=60 / segundos * compas.ticks_por_pulso / TICKS_POR_NEGRA,
            numerador=compas.numerador,
            denominador=compas.denominador,
            compas_1=max(0.0, compas_1),
            margen=margen,
        ),
        Deteccion.ENCONTRADO,
    )


def _parecidos(golpes: np.ndarray) -> np.ndarray:
    """Cuánto se parece la canción a sí misma un rato después, para cada retraso."""
    trozo = min(_TROZO, len(golpes))
    suma = np.zeros(trozo)
    for desde in range(0, len(golpes) - trozo + 1, max(1, trozo // 4)):
        parte = golpes[desde : desde + trozo]
        parte = parte - parte.mean()
        parecido = np.fft.irfft(np.abs(np.fft.rfft(parte, 2 * trozo)) ** 2)[:trozo]
        if parecido[0] > 0:
            # Con más retraso se comparan menos muestras.
            suma += parecido / parecido[0] / (1 - np.arange(trozo) / trozo + 0.05)
    return suma / max(1, len(range(0, len(golpes) - trozo + 1, max(1, trozo // 4))))


def _buscar_periodo(golpes: np.ndarray) -> tuple[float, float]:
    """El pulso más probable, en medidas, y lo claro que está, de 0 a 1."""
    # Un poco borroso, porque los músicos no son exactos.
    nucleo = np.hanning(9)
    parecidos = _parecidos(np.convolve(golpes, nucleo / nucleo.sum(), "same"))
    tempos = np.geomspace(_TEMPO_MINIMO, _TEMPO_MAXIMO, 1200)
    periodos = 60 * POR_SEGUNDO / tempos
    retrasos = np.arange(len(parecidos))

    def repetido(veces: tuple[int, ...], pesos: tuple[float, ...] | None = None) -> np.ndarray:
        valores = [np.interp(periodos * n, retrasos, parecidos) for n in veces]
        return np.average(valores, axis=0, weights=pesos)

    # Un pulso de verdad se repite también cada dos, cada tres y cada cuatro.
    corriente = np.exp(-0.5 * (np.log2(tempos / _TEMPO_CORRIENTE) / _OCTAVAS_CORRIENTES) ** 2)
    mejor = int(np.argmax(repetido((1, 2, 3, 4), (1, 1, 0.5, 1)) * corriente))
    # Y si el tempo es fijo, también de un compás a los siguientes, sea a cuatro o a tres.
    claridad = max(repetido((1, 2, 4, 8))[mejor], repetido((1, 3, 6))[mejor])
    return float(periodos[mejor]), float(claridad)


def _afinar(golpes: np.ndarray, periodo: float) -> float:
    """El periodo cercano con el que coinciden los golpes de toda la canción."""
    largo = 2 ** (len(golpes) * 8).bit_length()
    espectro = np.abs(np.fft.rfft(golpes - golpes.mean(), largo))
    cerca = np.arange(int(largo / periodo * 0.994), int(largo / periodo * 1.006) + 2)
    suma = sum(np.interp(cerca * n, np.arange(len(espectro)), espectro) for n in (1, 2, 3, 4))
    return largo / float(cerca[np.argmax(suma)])


def _plegar(golpes: np.ndarray, periodo: float, desde: int = 0) -> np.ndarray:
    """La media de todos los pulsos, uno encima de otro."""
    casillas = _CASILLAS
    fase = (np.arange(desde, desde + len(golpes)) / periodo) % 1 * casillas
    abajo = fase.astype(int)
    parte = fase - abajo
    suma = np.bincount(abajo, golpes * (1 - parte), casillas)
    suma += np.bincount((abajo + 1) % casillas, golpes * parte, casillas)
    veces = np.bincount(abajo, 1 - parte, casillas)
    veces += np.bincount((abajo + 1) % casillas, parte, casillas)
    return suma / np.maximum(veces, 1e-9)


def _seguir(golpes: np.ndarray, periodo: float) -> tuple[float, float, float]:
    """Mira si los golpes siguen en su sitio a lo largo de la canción.

    Da el periodo corregido, lo que puede equivocarse el tempo, en tanto por uno, y la parte de la
    canción que encaja.
    """
    trozo = min(len(golpes), max(int(8 * periodo), 6 * POR_SEGUNDO))
    casillas = _CASILLAS
    comun = _plegar(golpes, periodo)
    comun = comun - comun.mean()
    centros, desvios, pesos = [], [], []
    for desde in range(0, len(golpes) - trozo + 1, trozo // 2):
        propio = _plegar(golpes[desde : desde + trozo], periodo, desde)
        propio = propio - propio.mean()
        parecido = np.fft.irfft(np.fft.rfft(propio) * np.conj(np.fft.rfft(comun)), casillas)
        mejor = int(np.argmax(parecido))
        norma = np.sqrt((propio**2).sum() * (comun**2).sum())
        if norma == 0:
            continue
        # Si un trozo lleva el peso a contratiempo no es que se haya movido: cuenta igual.
        medio = casillas / 2
        desvio = (mejor + _cima(parecido, mejor) + medio / 2) % medio - medio / 2
        centros.append(desde + trozo / 2)
        desvios.append(desvio / casillas * periodo / POR_SEGUNDO)
        pesos.append(max(0.0, parecido[mejor] / norma))
    centros, desvios, pesos = map(np.array, (centros, desvios, pesos))
    if len(centros) < 3:
        return periodo, 0.005, 1.0
    recta = np.polyfit(centros, desvios, 1, w=pesos + 1e-6)
    for _ in range(3):
        restos = np.abs(desvios - np.polyval(recta, centros))
        fiables = pesos * (restos < _DESVIO_MAXIMO)
        if fiables.sum() < 0.3 * pesos.sum():
            break
        recta = np.polyfit(centros, desvios, 1, w=fiables + 1e-9)
    restos = np.abs(desvios - np.polyval(recta, centros))
    # Un trozo en el que el pulso se mueve sale borroso y se parece poco a los demás.
    encaja = float(np.mean((restos < _DESVIO_MAXIMO) & (pesos > _PARECIDO_MINIMO)))
    corregido = periodo * (1 + recta[0] * POR_SEGUNDO)
    segundos = len(golpes) / POR_SEGUNDO
    margen = float(np.clip(2 * np.median(restos) + 0.01, 0.01, 0.05) / segundos)
    return corregido, margen, encaja


def _cima(valores: np.ndarray, i: int) -> float:
    """Dónde está el máximo entre las casillas vecinas."""
    a, b, c = valores[i - 1], valores[i], valores[(i + 1) % len(valores)]
    fondo = a - 2 * b + c
    return float(0.5 * (a - c) / fondo) if fondo else 0.0


def _buscar_primer_pulso(
    contexto: ContextoTrabajo, canonico: Path, ataques: Ataques, periodo: float, por_compas: int
) -> float:
    """La posición del primer pulso.

    El golpe más fuerte no siempre es el pulso: en la música de baile, el platillo y el bajo suenan
    justo en medio. Entre uno y otro decide la armonía, porque los acordes cambian en el pulso.
    """
    todos, graves = (_plegar(lista, periodo) for lista in (ataques.todos, ataques.graves))
    medio = _CASILLAS // 2

    def cerca(i: int, lista: np.ndarray) -> int:
        return max(((i + n) % _CASILLAS for n in range(-5, 6)), key=lambda n: lista[n])

    golpe = int(np.argmax(todos))
    enfrente = cerca(golpe + medio, todos)
    if todos[enfrente] < todos[golpe] / 2:
        return (golpe + _cima(todos, golpe)) % _CASILLAS / _CASILLAS * periodo
    a_favor = 0.0
    for lista in (todos, graves):
        diferencia = lista[cerca(golpe, lista)] - lista[cerca(enfrente, lista)]
        a_favor += 0.2 * diferencia / (lista.max() or 1)

    desde = golpe / _CASILLAS * periodo
    instantes = ataques.instante(np.arange(desde, len(ataques.todos), periodo / 2))
    cambios = _cambios(*_leer_armonia(contexto, canonico, instantes, periodo / 2 / POR_SEGUNDO))
    # Cada medio pulso del compás por separado: los acordes no cambian en todos.
    veces = 2 * por_compas
    medias = np.array([cambios[i::veces].mean() for i in range(veces)]) / (cambios.std() + 1e-9)
    en_el_golpe, en_medio = medias[::2], medias[1::2]
    a_favor += 3 * (en_el_golpe.mean() - en_medio.mean())
    a_favor += 0.5 * (en_el_golpe.max() - en_medio.max())

    elegida = golpe if a_favor >= 0 else enfrente
    return (elegida + _cima(todos, elegida)) % _CASILLAS / _CASILLAS * periodo


def _cambios(armonia: np.ndarray, volumen: np.ndarray) -> np.ndarray:
    """Cuánto cambian las notas que suenan respecto al trozo anterior.

    Que una nota se apague no es un cambio: si queda menos de la quinta parte, cuenta menos.
    """
    cambios = np.zeros(len(armonia))
    cambios[1:] = 1 - (armonia[1:] * armonia[:-1]).sum(axis=1)
    queda = volumen[1:] / np.maximum(volumen[:-1], 1e-9)
    cambios[1:] *= np.minimum(1, 5 * queda) * (volumen[1:] > 0.02 * volumen.max(initial=0))
    return cambios


def _buscar_compas_1(
    contexto: ContextoTrabajo,
    canonico: Path,
    ataques: Ataques,
    instantes: np.ndarray,
    periodo: float,
    por_compas: int,
) -> float:
    """El primer pulso fuerte desde que empieza la música."""
    alrededor = max(1, round(0.12 * periodo * POR_SEGUNDO))
    sitios = np.round(instantes * POR_SEGUNDO).astype(int)

    def golpe(lista: np.ndarray) -> np.ndarray:
        return np.array(
            [lista[max(0, s - alrededor) : s + alrededor + 1].max(initial=0) for s in sitios]
        )

    armonia, volumen = _leer_armonia(contexto, canonico, instantes, periodo)
    cambios = _cambios(armonia, volumen)
    peso = np.zeros(por_compas)
    for valores, cuanto in (
        (cambios, 1.0),
        (golpe(ataques.graves), 0.7),
        (golpe(ataques.todos), 0.3),
    ):
        medias = np.array([valores[i::por_compas].mean() for i in range(por_compas)])
        peso += cuanto * (medias - medias.mean()) / (valores.std() + 1e-9)
    fuerte = int(np.argmax(peso))
    suena = np.flatnonzero(volumen > 0.05 * np.percentile(volumen, 90))
    empieza = int(suena[0]) if len(suena) else 0
    primero = empieza + (fuerte - empieza) % por_compas
    return float(instantes[min(primero, len(instantes) - 1)])


def _leer_armonia(
    contexto: ContextoTrabajo, canonico: Path, instantes: np.ndarray, periodo: float
) -> tuple[np.ndarray, np.ndarray]:
    """Cuánto suena cada una de las 12 notas desde cada instante, y su volumen."""
    armonia = np.zeros((len(instantes), 12))
    volumen = np.zeros(len(instantes))
    with wave.open(str(canonico), "rb") as archivo:
        frecuencia = archivo.getframerate()
        muestras = int(periodo * frecuencia)
        hercios = np.fft.rfftfreq(muestras, 1 / frecuencia)
        sirven = np.flatnonzero((hercios > 60) & (hercios < 2000))
        notas = np.round(12 * np.log2(hercios[sirven] / 440)).astype(int) % 12
        ventana = np.hanning(muestras)
        for i, instante in enumerate(instantes):
            contexto.comprobar_cancelacion()
            desde = int(instante * frecuencia)
            if desde + muestras > archivo.getnframes():
                break
            archivo.setpos(desde)
            onda = leer_mono(archivo, muestras)
            volumen[i] = np.sqrt((onda**2).mean())
            espectro = np.abs(np.fft.rfft(onda * ventana))[sirven]
            armonia[i] = np.bincount(notas, espectro, 12)
    normas = np.linalg.norm(armonia, axis=1, keepdims=True)
    return armonia / np.maximum(normas, 1e-9), volumen
