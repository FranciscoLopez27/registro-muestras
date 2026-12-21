from storage import cargar_muestras, guardar_muestras
from lab_rules import validar_muestra, generar_id
from models import numero_de_id, Muestra, Analisis


class RegistroMuestras:
    """El registro completo de muestras del laboratorio, asociado a un archivo.

    Guarda las muestras válidas y los registros en cuarentena (los que no
    pasaron la validación de integridad al cargar). Ambas colecciones están
    protegidas: se pueden consultar, pero solo cambian mediante los métodos
    del registro. Recuerda la ruta de su archivo para guardar en él.
    """
    def __init__(self, ruta):
        """Crea un registro vacío asociado al archivo de la ruta indicada.

        No lee el archivo: para cargar los datos existentes se usa desde_archivo.
        """
        self._muestras = []
        self._cuarentena = []
        self._ruta = ruta

    @property
    def muestras(self):
        """Las muestras válidas del registro, como tupla de solo lectura."""
        return tuple(self._muestras)

    @property
    def cuarentena(self):
        """Los registros en cuarentena, sin modificar, como tupla de solo lectura."""
        return tuple(self._cuarentena)

    @property
    def ruta(self):
        """La ruta del archivo donde se guardan los datos del registro."""
        return self._ruta

    @classmethod
    def desde_archivo(cls, ruta):
        """Crea un registro con los datos cargados desde el archivo indicado.

        Si el archivo no existe, devuelve un registro vacío.
        Lanza ErrorIntegridad si el archivo está dañado y no se puede leer;
        el error no se atiende aquí, porque decidir qué hacer es tarea de
        quien habla con el usuario.
        """
        registro = cls(ruta)
        lista_muestras, lista_cuarentena = cargar_muestras(ruta)
        registro._muestras = lista_muestras
        registro._cuarentena = lista_cuarentena
        return registro

    def guardar(self):
        """Guarda las muestras del registro en su base de datos.

        Inserta las muestras nuevas y actualiza las existentes. Los registros
        en cuarentena no se tocan: permanecen en la base sin modificar.
        """
        guardar_muestras(self._muestras, self._ruta)

    def agregar_muestra(self, datos_muestra):
        """Registra una muestra nueva a partir de los datos ingresados por el usuario.

        datos_muestra: diccionario con el cliente, la descripción y la lista de
        análisis (cada uno con código, nombre, norma, unidad y límite).

        Valida los datos con validar_muestra. Si son válidos, crea la muestra con
        un id nuevo (ver siguiente_numero_de_id), le agrega sus análisis y la
        guarda en el registro. No la guarda en el archivo: para eso se usa guardar.

        Devuelve una tupla (id, errores): el id de la muestra nueva y una lista
        vacía si se registró, o (None, errores) si los datos no son válidos.
        Los errores de agregar_analisis no se atrapan: después de validar_muestra
        no deberían ocurrir, y si ocurrieran indicarían un error del programa.
        """
        lista_errores = validar_muestra(datos_muestra)
        if not lista_errores:
            id_muestra = generar_id(self.siguiente_numero_de_id())
            nueva_muestra = Muestra(id_muestra, datos_muestra["cliente"], datos_muestra["descripcion"])
            for analisis in datos_muestra["analisis"]:
                nuevo_analisis = Analisis(analisis["codigo"], analisis["nombre"], analisis["norma"],
                                        analisis["unidad"], analisis["limite"])
                nueva_muestra.agregar_analisis(nuevo_analisis)
            self._muestras.append(nueva_muestra)
            return(nueva_muestra.id_muestra, lista_errores)
        return(None, lista_errores)

    def siguiente_numero_de_id(self):
        """Devuelve el número que corresponde a la siguiente muestra nueva.

        Es el número más alto ya usado, más uno, considerando las muestras y los
        registros en cuarentena que tengan un id legible. Así, los ids de la
        cuarentena quedan reservados y nunca se repiten. Si no hay ningún id,
        devuelve 1.
        """
        lista_de_numeros = []
        for muestra in self._muestras:
            lista_de_numeros.append(numero_de_id(muestra.id_muestra))
        for registro in self._cuarentena:
            if isinstance(registro, dict):
                identificador_registro = numero_de_id(registro.get("id_muestra"))
                if identificador_registro is not None:
                    lista_de_numeros.append(identificador_registro)
        return max(lista_de_numeros, default=0) + 1

    def buscar(self, id_muestra):
        """Busca una muestra por su id, sin distinguir mayúsculas ni espacios.

        Devuelve la muestra, o None si no existe. Los registros en cuarentena
        no se buscan, porque no son muestras válidas.
        """
        id_muestra = id_muestra.upper().replace(" ","")
        return next((muestra for muestra in self._muestras if id_muestra == muestra.id_muestra), None)

    def fuera_norma(self):
        """Devuelve la lista de muestras con al menos un análisis fuera de
        especificación, sin importar su estado. Los análisis sin resultado
        no cuentan."""
        return [muestra for muestra in self._muestras
                if any(analisis.fuera_especificacion for analisis in muestra.analisis)]
