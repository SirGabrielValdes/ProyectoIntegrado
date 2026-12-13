// App nativa del SGR (Expo / React Native): tubo de trabajo en terreno.
import { useCallback, useEffect, useState } from "react";
import { Alert, BackHandler, Image, Pressable, Text, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { alVencerSesion, api, cargarSesion, salir, servidorActual } from "./src/api";
import { color } from "./src/tema";
import { Cargando } from "./src/ui";
import Detalle from "./src/pantallas/Detalle";
import Ingreso from "./src/pantallas/Ingreso";
import Lista from "./src/pantallas/Lista";
import Nuevo from "./src/pantallas/Nuevo";

export default function App() {
  const [listo, setListo] = useState(false);
  const [servidor, setServidor] = useState("");
  const [usuario, setUsuario] = useState(null);
  const [formulario, setFormulario] = useState(null);
  const [pantalla, setPantalla] = useState({ nombre: "ingreso" });
  const [historial, setHistorial] = useState([]);
  const [mensaje, setMensaje] = useState("");
  const [recargar, setRecargar] = useState(0);

  const cargarFormulario = useCallback(async () => {
    try {
      setFormulario(await api("formulario/"));
    } catch (e) {
      // La lista se muestra igual; las acciones quedan ocultas sin el formulario.
    }
  }, []);

  useEffect(() => {
    alVencerSesion(() => {
      setUsuario(null);
      setFormulario(null);
      setHistorial([]);
      setMensaje("Su sesión venció. Ingrese nuevamente.");
      setPantalla({ nombre: "ingreso" });
    });
    cargarSesion().then((d) => {
      setServidor(d.servidor);
      if (d.token) {
        setUsuario(d.usuario);
        setPantalla({ nombre: "lista" });
        cargarFormulario();
      }
      setListo(true);
    });
  }, [cargarFormulario]);

  const ir = (nueva) => {
    setHistorial((h) => [...h, pantalla]);
    setPantalla(nueva);
  };
  const volver = useCallback(() => {
    if (!historial.length) return false;
    setPantalla(historial[historial.length - 1]);
    setHistorial((h) => h.slice(0, -1));
    return true;
  }, [historial]);
  const pestana = (nombre) => {
    setHistorial([]);
    setPantalla({ nombre });
  };

  useEffect(() => {
    const sub = BackHandler.addEventListener("hardwareBackPress", volver);
    return () => sub.remove();
  }, [volver]);

  function cerrarSesion() {
    Alert.alert("¿Cerrar sesión?", "Deberá ingresar nuevamente con su usuario y contraseña.", [
      { text: "Cancelar", style: "cancel" },
      {
        text: "Salir",
        style: "destructive",
        onPress: async () => {
          await salir();
          setUsuario(null);
          setFormulario(null);
          setHistorial([]);
          setMensaje("");
          setPantalla({ nombre: "ingreso" });
        },
      },
    ]);
  }

  const titulos = { ingreso: "Ingresar", lista: "Compromisos", detalle: "Compromiso", nuevo: "Nuevo compromiso" };
  const conSesion = pantalla.nombre !== "ingreso";

  let contenido;
  if (!listo) contenido = <Cargando />;
  else if (pantalla.nombre === "ingreso")
    contenido = (
      <Ingreso
        servidorInicial={servidor}
        mensaje={mensaje}
        alIngresar={(u) => {
          setUsuario(u);
          setServidor(servidorActual());
          setMensaje("");
          setPantalla({ nombre: "lista" });
          cargarFormulario();
        }}
      />
    );
  else if (pantalla.nombre === "lista") contenido = <Lista usuario={usuario} recargar={recargar} abrir={(id) => ir({ nombre: "detalle", id })} />;
  else if (pantalla.nombre === "detalle")
    contenido = <Detalle key={pantalla.id} id={pantalla.id} formulario={formulario} alCambiar={() => setRecargar((n) => n + 1)} />;
  else if (pantalla.nombre === "nuevo")
    contenido = formulario ? (
      <Nuevo
        formulario={formulario}
        alCrear={(id) => {
          setRecargar((n) => n + 1);
          setHistorial([{ nombre: "lista" }]);
          setPantalla({ nombre: "detalle", id });
        }}
      />
    ) : (
      <Cargando />
    );

  return (
    <SafeAreaProvider>
      <StatusBar style="light" backgroundColor={color.rojo} />
      <SafeAreaView edges={["top"]} style={{ backgroundColor: color.rojo }}>
        <View style={{ flexDirection: "row", alignItems: "center", height: 56, paddingHorizontal: 12, gap: 10 }}>
          {historial.length ? (
            <Pressable onPress={volver} accessibilityRole="button" accessibilityLabel="Volver" style={estiloBotonCabecera}>
              <Text style={{ color: color.blanco, fontSize: 20, lineHeight: 22 }}>‹</Text>
            </Pressable>
          ) : null}
          <Image source={require("./assets/logo-blanco.png")} style={{ width: 80, height: 22 }} resizeMode="contain" accessibilityLabel="La Serena" />
          <Text style={{ color: color.blanco, fontSize: 17, fontWeight: "700", flex: 1 }} numberOfLines={1}>
            {pantalla.nombre === "detalle" ? titulos.detalle : titulos[pantalla.nombre]}
          </Text>
          {conSesion ? (
            <Pressable onPress={cerrarSesion} accessibilityRole="button" style={estiloBotonCabecera}>
              <Text style={{ color: color.blanco, fontWeight: "600" }}>Salir</Text>
            </Pressable>
          ) : null}
        </View>
      </SafeAreaView>
      <View style={{ flex: 1, backgroundColor: color.fondo }}>{contenido}</View>
      {conSesion ? (
        <SafeAreaView edges={["bottom"]} style={{ backgroundColor: color.blanco, borderTopWidth: 1, borderTopColor: color.gris200 }}>
          <View style={{ flexDirection: "row", height: 56 }}>
            <Pestana texto="Compromisos" icono="☰" activa={pantalla.nombre === "lista" || pantalla.nombre === "detalle"} onPress={() => pestana("lista")} />
            {formulario && formulario.puede_crear ? <Pestana texto="Nuevo" icono="+" activa={pantalla.nombre === "nuevo"} onPress={() => pestana("nuevo")} /> : null}
          </View>
        </SafeAreaView>
      ) : null}
    </SafeAreaProvider>
  );
}

const estiloBotonCabecera = { borderWidth: 1, borderColor: "rgba(255,255,255,.6)", borderRadius: 8, paddingHorizontal: 10, paddingVertical: 6, minWidth: 36, alignItems: "center" };

function Pestana({ texto, icono, activa, onPress }) {
  const c = activa ? color.rojo : color.gris;
  return (
    <Pressable onPress={onPress} accessibilityRole="tab" accessibilityState={{ selected: activa }} style={{ flex: 1, alignItems: "center", justifyContent: "center" }}>
      <Text style={{ color: c, fontSize: 20, lineHeight: 22 }}>{icono}</Text>
      <Text style={{ color: c, fontSize: 12, fontWeight: activa ? "700" : "500" }}>{texto}</Text>
    </Pressable>
  );
}
