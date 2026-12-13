import { useCallback, useEffect, useState } from "react";
import { Alert, Image, RefreshControl, ScrollView, Text, View } from "react-native";
import * as ImagePicker from "expo-image-picker";
import { ImageManipulator, SaveFormat } from "expo-image-manipulator";
import { api } from "../api";
import { PASOS, color, fecha } from "../tema";
import { Boton, Campo, Cargando, Chip, Tarjeta, s } from "../ui";

const MAX_LADO = 1600;
const ESTADO_EVIDENCIA = { PENDIENTE: "Pendiente", APROBADA: "Aprobada", RECHAZADA: "Rechazada" };

// Reduce la foto a 1600 px por lado y JPEG 85 % antes de subirla (ahorra datos móviles).
async function comprimir(asset) {
  const ctx = ImageManipulator.manipulate(asset.uri);
  if (Math.max(asset.width || 0, asset.height || 0) > MAX_LADO) {
    ctx.resize(asset.width >= asset.height ? { width: MAX_LADO } : { height: MAX_LADO });
  }
  const ref = await ctx.renderAsync();
  const r = await ref.saveAsync({ compress: 0.85, format: SaveFormat.JPEG });
  return r.uri;
}

export default function Detalle({ id, formulario, alCambiar }) {
  const [c, setC] = useState(null);
  const [error, setError] = useState("");
  const [foto, setFoto] = useState(null);
  const [descripcion, setDescripcion] = useState("");
  const [subiendo, setSubiendo] = useState(false);
  const [avanzando, setAvanzando] = useState(false);
  const [refrescando, setRefrescando] = useState(false);

  const cargar = useCallback(async () => {
    try {
      setC(await api(`compromisos/${id}/`));
      setError("");
    } catch (e) {
      if (e.estado !== 401) setError(e.error);
    }
  }, [id]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  async function elegir(camara) {
    const permiso = camara ? await ImagePicker.requestCameraPermissionsAsync() : await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permiso.granted) {
      Alert.alert("Permiso requerido", camara ? "Autorice el uso de la cámara para fotografiar la evidencia." : "Autorice el acceso a la galería para elegir la foto.");
      return;
    }
    const opciones = { mediaTypes: ["images"], quality: 1 };
    const r = camara ? await ImagePicker.launchCameraAsync(opciones) : await ImagePicker.launchImageLibraryAsync(opciones);
    if (!r.canceled && r.assets && r.assets[0]) setFoto(r.assets[0]);
  }

  async function subir() {
    if (!foto) return;
    setSubiendo(true);
    try {
      const uri = await comprimir(foto);
      const datos = new FormData();
      datos.append("foto", { uri, name: "evidencia.jpg", type: "image/jpeg" });
      datos.append("descripcion", descripcion.trim());
      await api(`compromisos/${id}/evidencias/`, { method: "POST", body: datos });
      setFoto(null);
      setDescripcion("");
      Alert.alert("Evidencia enviada", "La foto quedó pendiente de aprobación por el delegado.");
      await cargar();
    } catch (e) {
      if (e.estado !== 401) Alert.alert("No se pudo subir", e.error || "Intente nuevamente.");
    } finally {
      setSubiendo(false);
    }
  }

  function avanzar() {
    const cierre = c.siguiente.estado === "REALIZADO";
    Alert.alert(
      cierre ? "¿Cerrar el compromiso?" : "¿Avanzar etapa?",
      cierre ? `${c.codigo} quedará como «Realizado».` : `${c.codigo} pasará a «${c.siguiente.texto}».`,
      [
        { text: "Cancelar", style: "cancel" },
        {
          text: cierre ? "Cerrar" : "Avanzar",
          onPress: async () => {
            setAvanzando(true);
            try {
              setC(await api(`compromisos/${id}/avanzar/`, { method: "POST", json: {} }));
              alCambiar();
              await cargar();
            } catch (e) {
              if (e.estado !== 401) Alert.alert("No se pudo mover", e.error);
            } finally {
              setAvanzando(false);
            }
          },
        },
      ]
    );
  }

  if (error && !c) return <Text style={[s.error, { padding: 16 }]}>{error}</Text>;
  if (!c) return <Cargando />;

  const indice = PASOS.findIndex((p) => p[0] === c.estado);
  const editar = formulario && formulario.puede_editar;
  const cierre = c.siguiente && c.siguiente.estado === "REALIZADO";

  return (
    <ScrollView
      contentContainerStyle={{ padding: 16 }}
      keyboardShouldPersistTaps="handled"
      refreshControl={
        <RefreshControl
          refreshing={refrescando}
          colors={[color.rojo]}
          onRefresh={async () => {
            setRefrescando(true);
            await cargar();
            setRefrescando(false);
          }}
        />
      }
    >
      <Tarjeta>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <Text style={s.codigo}>{c.codigo}</Text>
          <Chip estado={c.estado} texto={c.estado_texto} />
        </View>
        <Text style={[s.titulo, { fontSize: 20 }]}>{c.titulo}</Text>
        <View style={{ flexDirection: "row", marginVertical: 12 }} accessibilityLabel={`Etapa ${indice + 1} de 4: ${c.estado_texto}`}>
          {PASOS.map(([clave, texto], i) => (
            <View key={clave} style={{ flex: 1, marginRight: i < 3 ? 4 : 0 }}>
              <View style={{ height: 5, borderRadius: 3, backgroundColor: i <= indice ? color.rojo : color.gris200 }} />
              <Text style={{ fontSize: 11, textAlign: "center", marginTop: 4, color: i <= indice ? color.tinta : color.gris, fontWeight: i <= indice ? "600" : "400" }}>{texto}</Text>
            </View>
          ))}
        </View>
        {[
          ["Solicitante", c.solicitante],
          ["Responsable", c.responsable],
          ["Delegación", c.delegacion],
          ["Área de apoyo", c.area_apoyo],
          ["Ingresado", fecha(c.creado)],
          ["Detalle", c.descripcion],
        ]
          .filter((x) => x[1])
          .map(([k, v]) => (
            <View key={k} style={{ marginTop: 8 }}>
              <Text style={s.meta}>{k}</Text>
              <Text style={{ fontSize: 16, color: color.tinta }}>{v}</Text>
            </View>
          ))}
      </Tarjeta>

      <Tarjeta>
        <Text style={s.h2}>Evidencias fotográficas ({c.evidencias.length})</Text>
        {c.evidencias.length ? (
          c.evidencias.map((e) => (
            <View key={e.id} style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 10, borderTopWidth: 1, borderTopColor: color.gris200 }}>
              <View style={{ flex: 1, paddingRight: 8 }}>
                <Text style={{ fontWeight: "600", color: color.tinta }}>{e.descripcion || "Foto de evidencia"}</Text>
                <Text style={s.meta}>
                  {fecha(e.subida_en)}
                  {e.origen === "APP" ? " · desde la app" : ""}
                </Text>
                {e.comentario_revision ? <Text style={s.meta}>Revisión: {e.comentario_revision}</Text> : null}
              </View>
              <Chip estado={e.estado} texto={ESTADO_EVIDENCIA[e.estado] || e.estado} />
            </View>
          ))
        ) : (
          <Text style={s.ayuda}>Aún no hay evidencias.</Text>
        )}

        {editar && c.estado !== "REALIZADO" ? (
          <View style={{ marginTop: 12 }}>
            <Text style={[s.h2, { fontSize: 16 }]}>Adjuntar evidencia</Text>
            {foto ? <Image source={{ uri: foto.uri }} style={{ width: "100%", aspectRatio: (foto.width || 4) / (foto.height || 3), borderRadius: 8, marginBottom: 8 }} accessibilityLabel="Vista previa de la foto" /> : null}
            <View style={{ flexDirection: "row", gap: 8 }}>
              <View style={{ flex: 1 }}>
                <Boton titulo="Tomar foto" variante="neutro" onPress={() => elegir(true)} />
              </View>
              <View style={{ flex: 1 }}>
                <Boton titulo="Galería" variante="neutro" onPress={() => elegir(false)} />
              </View>
            </View>
            {foto ? (
              <View style={{ marginTop: 8 }}>
                <Campo etiqueta="Descripción (opcional)" value={descripcion} onChangeText={setDescripcion} maxLength={200} placeholder="Ej.: trabajo terminado" />
                <Boton titulo="Subir evidencia" onPress={subir} cargando={subiendo} />
              </View>
            ) : null}
            <Text style={[s.ayuda, { marginTop: 8 }]}>La foto queda pendiente hasta que el delegado la apruebe.</Text>
          </View>
        ) : null}
      </Tarjeta>

      {editar && c.siguiente ? (
        <Tarjeta>
          <Text style={s.h2}>{cierre ? "Cierre del compromiso" : "Avance"}</Text>
          <Text style={s.ayuda}>
            {cierre
              ? c.tiene_evidencia_aprobada
                ? "Tiene evidencia aprobada: puede cerrarlo."
                : "Para cerrarlo necesita al menos una evidencia aprobada por el delegado."
              : "Las etapas avanzan de una en una y quedan en el historial."}
          </Text>
          <Boton
            titulo={cierre ? "Marcar como realizado" : `Mover a «${c.siguiente.texto}»`}
            variante={cierre ? "primario" : "secundario"}
            deshabilitado={cierre && !c.tiene_evidencia_aprobada}
            cargando={avanzando}
            onPress={avanzar}
          />
        </Tarjeta>
      ) : null}
    </ScrollView>
  );
}
