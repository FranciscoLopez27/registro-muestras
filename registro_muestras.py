from storage import cargar_muestras, guardar_muestras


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
        """Guarda las muestras y la cuarentena en el archivo del registro.

        Los registros en cuarentena se conservan sin modificar.
        Reemplaza el contenido anterior del archivo.
        """
        guardar_muestras(self._muestras, self._ruta, self._cuarentena)
