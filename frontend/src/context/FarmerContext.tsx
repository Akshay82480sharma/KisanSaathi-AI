import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { FarmerProfile } from '../types/api';

interface LocationCoords {
  latitude: number;
  longitude: number;
  district?: string;
}

interface FarmerContextType {
  farmerId: string;
  location: LocationCoords;
  isLocating: boolean;
  locationError: string | null;
  profile: FarmerProfile;
  requestLocation: () => Promise<void>;
  updateLocation: (coords: LocationCoords) => void;
}

const FarmerContext = createContext<FarmerContextType | undefined>(undefined);

// Default coordinates: Varanasi, Uttar Pradesh (Agricultural heartland)
const DEFAULT_LOCATION: LocationCoords = {
  latitude: 25.31,
  longitude: 82.97,
  district: 'Varanasi',
};

export const FarmerProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [farmerId] = useState<string>(() => {
    let id = localStorage.getItem('kisansaathi_farmer_id');
    if (!id) {
      // Deterministic fallback or random UUID
      id = 'farmer-demo-001';
      localStorage.setItem('kisansaathi_farmer_id', id);
    }
    return id;
  });

  const [location, setLocation] = useState<LocationCoords>(() => {
    const saved = localStorage.getItem('kisansaathi_location');
    if (saved) {
      try {
        return JSON.parse(saved);
      } catch {
        // ignore
      }
    }
    return DEFAULT_LOCATION;
  });

  const [isLocating, setIsLocating] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);

  const [profile] = useState<FarmerProfile>({
    farmer_id: farmerId,
    name: 'रामेश्वर सिंह (Rameshwar Singh)',
    phone_number: '+91 98765 43210',
    district: location.district || 'Varanasi',
    state: 'Uttar Pradesh',
    crops: ['गेहूं (Wheat)', 'टमाटर (Tomato)', 'सरसों (Mustard)'],
  });

  const updateLocation = useCallback((coords: LocationCoords) => {
    setLocation(coords);
    localStorage.setItem('kisansaathi_location', JSON.stringify(coords));
  }, []);

  const requestLocation = useCallback(async () => {
    if (!navigator.geolocation) {
      setLocationError('Geolocation is not supported by your browser');
      return;
    }

    setIsLocating(true);
    setLocationError(null);

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setIsLocating(false);
        const newCoords: LocationCoords = {
          latitude: parseFloat(pos.coords.latitude.toFixed(4)),
          longitude: parseFloat(pos.coords.longitude.toFixed(4)),
          district: 'स्थानीय क्षेत्र (Current GPS)',
        };
        updateLocation(newCoords);
      },
      (err) => {
        setIsLocating(false);
        console.warn('Geolocation error:', err);
        setLocationError(err.message || 'Unable to retrieve location');
      },
      { timeout: 10000, enableHighAccuracy: true }
    );
  }, [updateLocation]);

  useEffect(() => {
    // Optionally request location on startup
  }, []);

  return (
    <FarmerContext.Provider
      value={{
        farmerId,
        location,
        isLocating,
        locationError,
        profile,
        requestLocation,
        updateLocation,
      }}
    >
      {children}
    </FarmerContext.Provider>
  );
};

export function useFarmer(): FarmerContextType {
  const context = useContext(FarmerContext);
  if (!context) {
    throw new Error('useFarmer must be used within a FarmerProvider');
  }
  return context;
}
