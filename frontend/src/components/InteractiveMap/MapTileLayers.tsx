import { LayersControl, TileLayer } from 'react-leaflet';

/** Переключатель базовых слоёв: топография (по умолчанию) / OSM / спутник. */
export function MapTileLayers() {
  return (
    <LayersControl position="topright">
      <LayersControl.BaseLayer checked name="Рельеф (OpenTopoMap)">
        <TileLayer
          url="https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png"
          attribution="© OpenTopoMap (CC-BY-SA), © OpenStreetMap"
          maxZoom={17}
        />
      </LayersControl.BaseLayer>
      <LayersControl.BaseLayer name="Схема (OpenStreetMap)">
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution="© OpenStreetMap contributors"
        />
      </LayersControl.BaseLayer>
      <LayersControl.BaseLayer name="Спутник (Esri)">
        <TileLayer
          url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
          attribution="© Esri, Maxar, Earthstar Geographics"
        />
      </LayersControl.BaseLayer>
    </LayersControl>
  );
}
