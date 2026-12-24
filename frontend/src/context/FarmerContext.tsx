import React, { createContext, useCallback, useContext, useState } from 'react';

export interface Place {
  latitude: number;
  longitude: number;
  hi: string;
  en: string;
}

export const PLACES: Place[] = [
  { hi: 'वाराणसी', en: 'Varanasi', latitude: 25.31, longitude: 82.97 },
  { hi: 'मेरठ', en: 'Meerut', latitude: 28.98, longitude: 77.71 },
  { hi: 'दिल्ली', en: 'Delhi', latitude: 28.61, longitude: 77.21 },
  { hi: 'लुधियाना', en: 'Ludhiana', latitude: 30.9, longitude: 75.86 },
  { hi: 'नागपुर', en: 'Nagpur', latitude: 21.15, longitude: 79.09 },
  { hi: 'जयपुर', en: 'Jaipur', latitude: 26.91, longitude: 75.79 },
  { hi: 'पटना', en: 'Patna', latitude: 25.59, longitude: 85.14 },
  { hi: 'भोपाल', en: 'Bhopal', latitude: 23.26, longitude: 77.41 },
];

interface FarmerContextType {
  farmerId: string;
  place: Place;
  setPlace: (place: Place) => void;
  locate: () => void;
  locating: boolean;
  locateFailed: boolean;
}

const FarmerContext = createContext<FarmerContextType | undefined>(undefined);

const ID_KEY = 'kisansaathi_farmer_id';
const PLACE_KEY = 'kisansaathi_place';

/** One random ID per device. Older versions gave every visitor the same one, which mixed up their history. */
function loadId(): string {
  const saved = localStorage.getItem(ID_KEY);
  if (saved && saved !== 'farmer-demo-001') return saved;
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');
  const id = hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5');
  localStorage.setItem(ID_KEY, id);
  return id;
}

function loadPlace(): Place {
  try {
    const saved = JSON.parse(localStorage.getItem(PLACE_KEY) || 'null');
    if (saved && typeof saved.latitude === 'number' && typeof saved.longitude === 'number' && saved.hi) return saved;
  } catch {
    // Unreadable: use the default below
  }
  return PLACES[0];
}

export const FarmerProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [farmerId] = useState(loadId);
  const [place, setPlaceState] = useState(loadPlace);
  const [locating, setLocating] = useState(false);
  const [locateFailed, setLocateFailed] = useState(false);

  const setPlace = useCallback((next: Place) => {
    setPlaceState(next);
    setLocateFailed(false);
    localStorage.setItem(PLACE_KEY, JSON.stringify(next));
  }, []);

  const locate = useCallback(() => {
    if (!navigator.geolocation) return setLocateFailed(true);
    setLocating(true);
    setLocateFailed(false);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false);
        // Two decimals is about 1 km: enough for weather, without the exact field
        setPlace({
          hi: 'आपकी जगह',
          en: 'Your location',
          latitude: Number(coords.latitude.toFixed(2)),
          longitude: Number(coords.longitude.toFixed(2)),
        });
      },
      () => {
        setLocating(false);
        setLocateFailed(true);
      },
      { timeout: 10000 }
    );
  }, [setPlace]);

  return (
    <FarmerContext.Provider value={{ farmerId, place, setPlace, locate, locating, locateFailed }}>
      {children}
    </FarmerContext.Provider>
  );
};

export function useFarmer(): FarmerContextType {
  const context = useContext(FarmerContext);
  if (!context) throw new Error('useFarmer must be used within a FarmerProvider');
  return context;
}
