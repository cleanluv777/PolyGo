/// <reference types="@uiw/react-amap-types" />

import { SearchOutlined } from '@ant-design/icons';
import { Button, Input, List, Spin } from 'antd';
import { useEffect, useRef, useState } from 'react';

import styles from './index.module.css';

type PlaceSearchResult = {
  id: string;
  name: string;
  address: string;
  district: string;
  longitude: number;
  latitude: number;
};

type PlanLocationSearchProps = {
  amapKey: string;
  amapSecurityCode: string;
  value?: string;
  onLocationSelect: (location: { locationName: string; longitude: number; latitude: number }) => void;
};

type PoiLocation = {
  getLng?: () => number;
  getLat?: () => number;
};

type SearchPoi = {
  id?: string;
  name?: string;
  address?: string;
  district?: string;
  location?: PoiLocation;
};

type PlaceSearchResponse = {
  poiList?: {
    pois?: SearchPoi[];
  };
};

type PlaceSearchInstance = {
  search: (
    keyword: string,
    callback: (status: string, result: PlaceSearchResponse | string) => void,
  ) => void;
};

type AMapLoaderInstance = typeof AMap & {
  PlaceSearch: new (options: { pageSize: number; pageIndex: number }) => PlaceSearchInstance;
};

declare global {
  interface Window {
    _AMapSecurityConfig?: {
      securityJsCode: string;
    };
  }
}

const isValidCoordinate = (longitude: number, latitude: number) =>
  Number.isFinite(longitude) &&
  Number.isFinite(latitude) &&
  longitude >= -180 &&
  longitude <= 180 &&
  latitude >= -90 &&
  latitude <= 90;

const roundCoordinate = (coordinate: number) => Number(coordinate.toFixed(6));

function getPoiCoordinate(poi: SearchPoi): { longitude: number; latitude: number } | null {
  const location = poi.location;

  if (!location) {
    return null;
  }

  const longitude = typeof location.getLng === 'function' ? location.getLng() : undefined;
  const latitude = typeof location.getLat === 'function' ? location.getLat() : undefined;

  if (longitude === undefined || latitude === undefined || !isValidCoordinate(longitude, latitude)) {
    return null;
  }

  return {
    longitude: roundCoordinate(longitude),
    latitude: roundCoordinate(latitude),
  };
}

function normalizePoi(poi: SearchPoi, index: number): PlaceSearchResult | null {
  const coordinate = getPoiCoordinate(poi);

  if (!coordinate) {
    return null;
  }

  return {
    id: poi.id || `${poi.name}-${index}`,
    name: poi.name || '未命名地点',
    address: typeof poi.address === 'string' ? poi.address : '',
    district: typeof poi.district === 'string' ? poi.district : '',
    ...coordinate,
  };
}

function PlanLocationSearch({
  amapKey,
  amapSecurityCode,
  value = '',
  onLocationSelect,
}: PlanLocationSearchProps) {
  const [keyword, setKeyword] = useState(value);
  const [results, setResults] = useState<PlaceSearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const placeSearchRef = useRef<PlaceSearchInstance | null>(null);
  const searchRequestIdRef = useRef(0);

  const selectedSummary = value || '请选择出发地点';

  useEffect(() => {
    setKeyword(value);
  }, [value]);

  useEffect(() => {
    if (!amapKey) {
      setError('请配置高德地图 Key 后启用地点搜索。');
      return;
    }

    if (amapSecurityCode) {
      window._AMapSecurityConfig = { securityJsCode: amapSecurityCode };
    }

    let disposed = false;

    import('@amap/amap-jsapi-loader')
      .then(({ load }) => load({ key: amapKey, version: '2.0', plugins: ['AMap.PlaceSearch'] }))
      .then((AMapInstance) => {
        if (disposed) {
          return;
        }

        placeSearchRef.current = new (AMapInstance as AMapLoaderInstance).PlaceSearch({
          pageSize: 8,
          pageIndex: 1,
        });
        setError('');
      })
      .catch(() => {
        if (!disposed) {
          setError('地点搜索加载失败，请检查高德 Key、安全密钥或网络。');
        }
      });

    return () => {
      disposed = true;
    };
  }, [amapKey, amapSecurityCode]);

  function handleSearch() {
    const normalizedKeyword = keyword.trim();

    if (!normalizedKeyword) {
      setError('请输入出发地点');
      setResults([]);
      return;
    }

    if (!placeSearchRef.current) {
      setError('地点搜索尚未准备好，请稍后重试。');
      return;
    }

    const requestId = searchRequestIdRef.current + 1;
    searchRequestIdRef.current = requestId;
    setLoading(true);
    setError('');
    placeSearchRef.current.search(normalizedKeyword, (status, result) => {
      if (requestId !== searchRequestIdRef.current) {
        return;
      }

      setLoading(false);

      if (status !== 'complete' || typeof result === 'string' || !result.poiList?.pois?.length) {
        setResults([]);
        setError('未找到地点，请换个关键词');
        return;
      }

      const nextResults = result.poiList.pois
        .map((poi, index) => normalizePoi(poi, index))
        .filter((item): item is PlaceSearchResult => Boolean(item));

      setResults(nextResults);
      setError(nextResults.length ? '' : '未找到可用坐标的地点，请换个关键词');
    });
  }

  function handleSelect(result: PlaceSearchResult) {
    onLocationSelect({
      locationName: result.name,
      longitude: result.longitude,
      latitude: result.latitude,
    });
    setKeyword(result.name);
    setResults([]);
    setError('');
  }

  return (
    <div className={styles.locationSearchBox}>
      <Input.Search
        value={keyword}
        placeholder="搜索出发地点，例如 广州塔"
        enterButton={<Button type="primary" icon={<SearchOutlined />}>搜索</Button>}
        onChange={(event) => setKeyword(event.target.value)}
        onSearch={handleSearch}
      />
      <div className={styles.selectedLocation}>{selectedSummary}</div>
      {loading ? <Spin size="small" /> : null}
      {error ? <div className={styles.locationSearchError}>{error}</div> : null}
      {results.length ? (
        <List
          className={styles.locationResultList}
          size="small"
          dataSource={results}
          renderItem={(item) => (
            <List.Item className={styles.locationResultItem} onClick={() => handleSelect(item)}>
              <div>
                <strong>{item.name}</strong>
                <span>{[item.district, item.address].filter(Boolean).join(' · ')}</span>
              </div>
            </List.Item>
          )}
        />
      ) : null}
    </div>
  );
}

export default PlanLocationSearch;
