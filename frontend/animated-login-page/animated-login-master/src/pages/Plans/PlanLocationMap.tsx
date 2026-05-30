/// <reference types="@uiw/react-amap-types" />

import { APILoader, Map, useMapContext } from '@uiw/react-amap';
import { useLayoutEffect, useRef, useState } from 'react';

import styles from './index.module.css';

type PlanLocationMapProps = {
  amapKey: string;
  amapSecurityCode?: string;
  locationName: string;
  longitude: number;
  latitude: number;
  onLocationChange: (longitude: number, latitude: number, locationName?: string) => void;
};

declare global {
  interface Window {
    _AMapSecurityConfig?: {
      securityJsCode: string;
    };
  }
}

type MapClickEvent = {
  lnglat?: {
    getLng?: () => number;
    getLat?: () => number;
  };
};

const FALLBACK_LONGITUDE = 113.3245;
const FALLBACK_LATITUDE = 23.1291;

const isValidCoordinate = (longitude: number, latitude: number) =>
  Number.isFinite(longitude) &&
  Number.isFinite(latitude) &&
  longitude >= -180 &&
  longitude <= 180 &&
  latitude >= -90 &&
  latitude <= 90;

const roundCoordinate = (coordinate: number) => Number(coordinate.toFixed(6));

const getEventCoordinate = (event: MapClickEvent) => {
  if (!event?.lnglat) {
    return null;
  }

  const longitude = event.lnglat.getLng?.();
  const latitude = event.lnglat.getLat?.();

  if (longitude === undefined || latitude === undefined || !isValidCoordinate(longitude, latitude)) {
    return null;
  }

  return {
    longitude: roundCoordinate(longitude),
    latitude: roundCoordinate(latitude),
  };
};

function PlanLocationMarker({ position }: { position: [number, number] }) {
  const { AMap: AMapInstance, map } = useMapContext();
  const markerRef = useRef<AMap.Marker | null>(null);

  useLayoutEffect(() => {
    if (!AMapInstance || !map) {
      return;
    }

    if (!markerRef.current) {
      markerRef.current = new AMapInstance.Marker({ position });
      map.add(markerRef.current);
      return;
    }

    markerRef.current.setPosition(position);
  }, [AMapInstance, map, position]);

  useLayoutEffect(() => () => {
    if (markerRef.current && map) {
      map.remove(markerRef.current);
      markerRef.current = null;
    }
  }, [map]);

  return null;
}

function PlanLocationMap({
  amapKey,
  amapSecurityCode = '',
  longitude,
  latitude,
  onLocationChange,
}: PlanLocationMapProps) {
  const [configuredSecurityCode, setConfiguredSecurityCode] = useState<string | null>(null);

  useLayoutEffect(() => {
    if (!amapSecurityCode) {
      delete window._AMapSecurityConfig;
      setConfiguredSecurityCode(amapSecurityCode);
      return;
    }

    window._AMapSecurityConfig = { securityJsCode: amapSecurityCode };
    setConfiguredSecurityCode(amapSecurityCode);

    return () => {
      delete window._AMapSecurityConfig;
      setConfiguredSecurityCode(null);
    };
  }, [amapSecurityCode]);

  if (!amapKey) {
    return <div className={styles.mapEmptyState}>请配置高德地图 Key 后启用地图预览。</div>;
  }

  if (configuredSecurityCode !== amapSecurityCode) {
    return null;
  }

  const position: [number, number] = isValidCoordinate(longitude, latitude)
    ? [longitude, latitude]
    : [FALLBACK_LONGITUDE, FALLBACK_LATITUDE];

  return (
    <APILoader akey={amapKey} version="2.0">
      <Map
        center={position}
        zoom={14}
        style={{ height: 320 }}
        onClick={(event) => {
          const coordinate = getEventCoordinate(event as MapClickEvent);

          if (coordinate) {
            onLocationChange(coordinate.longitude, coordinate.latitude, '地图选点');
          }
        }}
      >
        <PlanLocationMarker position={position} />
      </Map>
    </APILoader>
  );
}

export default PlanLocationMap;
