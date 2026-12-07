import React, { useEffect, useRef, useState } from "react";
import "./LocationPicker.css";

const LEAFLET_VERSION = "1.9.4";

function hasCoordinates(latitude, longitude) {
    return latitude !== null && latitude !== undefined && latitude !== ""
        && longitude !== null && longitude !== undefined && longitude !== ""
        && Number.isFinite(Number(latitude)) && Number.isFinite(Number(longitude));
}
let leafletPromise;

function loadLeaflet() {
    if (typeof window !== "undefined" && window.L) return Promise.resolve(window.L);
    if (leafletPromise) return leafletPromise;

    leafletPromise = new Promise((resolve, reject) => {
        const existingCss = document.querySelector(`link[data-leaflet="${LEAFLET_VERSION}"]`);
        if (!existingCss) {
            const css = document.createElement("link");
            css.rel = "stylesheet";
            css.href = `https://unpkg.com/leaflet@${LEAFLET_VERSION}/dist/leaflet.css`;
            css.dataset.leaflet = LEAFLET_VERSION;
            document.head.appendChild(css);
        }

        const existingScript = document.querySelector(`script[data-leaflet="${LEAFLET_VERSION}"]`);
        if (existingScript) {
            existingScript.addEventListener("load", () => resolve(window.L), { once: true });
            existingScript.addEventListener("error", reject, { once: true });
            if (window.L) resolve(window.L);
            return;
        }

        const script = document.createElement("script");
        script.src = `https://unpkg.com/leaflet@${LEAFLET_VERSION}/dist/leaflet.js`;
        script.async = true;
        script.dataset.leaflet = LEAFLET_VERSION;
        script.onload = () => resolve(window.L);
        script.onerror = () => reject(new Error("Map library could not be loaded. Check your internet connection."));
        document.body.appendChild(script);
    }).catch((error) => {
        leafletPromise = null;
        throw error;
    });

    return leafletPromise;
}

function formatFeature(feature) {
    const p = feature?.properties || {};
    return p.name || p.street || p.city || p.county || p.state || p.country || "Selected location";
}

function formatReverseAddress(properties = {}) {
    const parts = [
        properties.housenumber,
        properties.street,
        properties.name,
        properties.suburb,
        properties.district,
        properties.city,
        properties.state,
        properties.postcode,
        properties.country,
    ].filter(Boolean);
    return [...new Set(parts)].join(", ");
}

async function reverseGeocode(latitude, longitude) {
    const response = await fetch(
        `https://photon.komoot.io/reverse?lat=${encodeURIComponent(latitude)}&lon=${encodeURIComponent(longitude)}`
    );
    if (!response.ok) throw new Error("Unable to find the address for this pin.");
    const result = await response.json();
    return formatReverseAddress(result.features?.[0]?.properties || {});
}

export default function LocationPicker({
    address = "",
    latitude = null,
    longitude = null,
    onChange,
    required = false,
}) {
    const mapElement = useRef(null);
    const mapRef = useRef(null);
    const markerRef = useRef(null);
    const onChangeRef = useRef(onChange);
    const [query, setQuery] = useState("");
    const [results, setResults] = useState([]);
    const [searching, setSearching] = useState(false);
    const [locating, setLocating] = useState(false);
    const [mapError, setMapError] = useState("");
    const [addressBusy, setAddressBusy] = useState(false);

    useEffect(() => { onChangeRef.current = onChange; }, [onChange]);

    useEffect(() => {
        let cancelled = false;
        let mapInstance;

        loadLeaflet().then((L) => {
            if (cancelled || !mapElement.current || mapRef.current) return;

            const hasSelectedCoordinates = hasCoordinates(latitude, longitude);
            const initialCenter = hasSelectedCoordinates
                ? [Number(latitude), Number(longitude)]
                : [20.5937, 78.9629];
            const initialZoom = hasSelectedCoordinates ? 15 : 5;

            mapInstance = L.map(mapElement.current, { scrollWheelZoom: true }).setView(initialCenter, initialZoom);
            L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
                attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors',
                maxZoom: 19,
            }).addTo(mapInstance);
            mapRef.current = mapInstance;

            if (hasSelectedCoordinates) {
                markerRef.current = L.marker(initialCenter, { draggable: true }).addTo(mapInstance);
                markerRef.current.on("dragend", async (event) => {
                    const point = event.target.getLatLng();
                    await selectCoordinates(point.lat, point.lng, true);
                });
            }

            mapInstance.on("click", async (event) => {
                await selectCoordinates(event.latlng.lat, event.latlng.lng, true);
            });

            setTimeout(() => mapInstance?.invalidateSize(), 100);
        }).catch((error) => {
            if (!cancelled) setMapError(error.message || "Unable to load map.");
        });

        return () => {
            cancelled = true;
            if (mapInstance) mapInstance.remove();
            if (mapRef.current === mapInstance) mapRef.current = null;
            markerRef.current = null;
        };
        // The map is initialized once; selected coordinates are synchronized below.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    useEffect(() => {
        const map = mapRef.current;
        const L = window.L;
        if (!map || !L) return;
        if (!hasCoordinates(latitude, longitude)) return;
        const point = [Number(latitude), Number(longitude)];
        if (!markerRef.current) markerRef.current = L.marker(point, { draggable: true }).addTo(map);
        markerRef.current.setLatLng(point);
        markerRef.current.off("dragend");
        markerRef.current.on("dragend", async (event) => {
            const position = event.target.getLatLng();
            await selectCoordinates(position.lat, position.lng, true);
        });
        map.setView(point, Math.max(map.getZoom(), 15));
    }, [latitude, longitude]);

    async function selectCoordinates(lat, lng, lookupAddress) {
        const roundedLat = Number(lat.toFixed(7));
        const roundedLng = Number(lng.toFixed(7));
        let nextAddress = address;
        const L = typeof window !== "undefined" ? window.L : null;
        if (mapRef.current && L) {
            if (!markerRef.current) markerRef.current = L.marker([roundedLat, roundedLng], { draggable: true }).addTo(mapRef.current);
            markerRef.current.setLatLng([roundedLat, roundedLng]);
            markerRef.current.off("dragend");
            markerRef.current.on("dragend", async (event) => {
                const position = event.target.getLatLng();
                await selectCoordinates(position.lat, position.lng, true);
            });
        }
        onChangeRef.current?.({ address: nextAddress, latitude: roundedLat, longitude: roundedLng });
        if (lookupAddress) {
            setAddressBusy(true);
            setMapError("");
            try {
                nextAddress = await reverseGeocode(roundedLat, roundedLng);
                if (nextAddress) onChangeRef.current?.({ address: nextAddress, latitude: roundedLat, longitude: roundedLng });
            } catch (error) {
                setMapError(error.message || "Address lookup failed. You can type the address manually.");
            } finally {
                setAddressBusy(false);
            }
        }
    }

async function searchLocations() {
    const value = query.trim();

    if (!value) return;

    setSearching(true);
    setMapError("");
    setResults([]);

    try {
        const response = await fetch(
            `https://photon.komoot.io/api/?q=${encodeURIComponent(value)}&limit=6`
        );

        if (!response.ok) {
            throw new Error("Location search is temporarily unavailable.");
        }

        const data = await response.json();

        setResults(data.features || []);

        if (!data.features?.length) {
            setMapError(
                "No matching locations found. Try a nearby landmark or PIN code."
            );
        }
    } catch (error) {
        setMapError(error.message || "Unable to search locations.");
    } finally {
        setSearching(false);
    }
}

    async function chooseResult(feature) {
        const coordinates = feature?.geometry?.coordinates;
        if (!coordinates || !mapRef.current) return;
        const [lng, lat] = coordinates;
        const point = [lat, lng];
        const L = window.L;
        if (!markerRef.current) markerRef.current = L.marker(point, { draggable: true }).addTo(mapRef.current);
        markerRef.current.setLatLng(point);
        markerRef.current.off("dragend");
        markerRef.current.on("dragend", async (event) => {
            const position = event.target.getLatLng();
            await selectCoordinates(position.lat, position.lng, true);
        });
        mapRef.current.setView(point, 16);
        const label = formatReverseAddress(feature.properties || {}) || formatFeature(feature);
        onChangeRef.current?.({ address: label, latitude: Number(lat.toFixed(7)), longitude: Number(lng.toFixed(7)) });
        setQuery(label);
        setResults([]);
    }

    function useCurrentLocation() {
        if (!navigator.geolocation) {
            setMapError("Location access is not supported by this browser.");
            return;
        }
        setLocating(true);
        setMapError("");
        navigator.geolocation.getCurrentPosition(
            async (position) => {
                const { latitude: lat, longitude: lng } = position.coords;
                const L = window.L;
                const point = [lat, lng];
                if (mapRef.current && L) {
                    if (!markerRef.current) markerRef.current = L.marker(point, { draggable: true }).addTo(mapRef.current);
                    markerRef.current.setLatLng(point);
                    markerRef.current.off("dragend");
                    markerRef.current.on("dragend", async (event) => {
                        const next = event.target.getLatLng();
                        await selectCoordinates(next.lat, next.lng, true);
                    });
                    mapRef.current.setView(point, 16);
                }
                await selectCoordinates(lat, lng, true);
                setLocating(false);
            },
            (error) => {
                setMapError(error.code === 1 ? "Location permission was denied. You can search or select the map manually." : "Unable to get your current location.");
                setLocating(false);
            },
            { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 }
        );
    }

    return (
        <div className="bp-location-picker">
            <div className="bp-location-search-row">
<div className="bp-location-search">
    <span aria-hidden="true">⌕</span>

    <input
        type="search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={(event) => {
            if (event.key === "Enter") {
                event.preventDefault();
                searchLocations();
            }
        }}
        placeholder="Search area, street, landmark or PIN code"
        aria-label="Search customer location"
    />

    <button
        type="button"
        disabled={searching}
        onClick={searchLocations}
    >
        {searching ? "Searching…" : "Search"}
    </button>
</div>
                <button className="bp-location-current" type="button" onClick={useCurrentLocation} disabled={locating}>
                    {locating ? "Locating…" : "◎ Use current location"}
                </button>
            </div>

            {results.length > 0 && (
                <div className="bp-location-results">
                    {results.map((feature, index) => (
                        <button type="button" key={`${feature.properties?.osm_id || index}-${index}`} onClick={() => chooseResult(feature)}>
                            <strong>{formatFeature(feature)}</strong>
                            <small>{formatReverseAddress(feature.properties || {})}</small>
                        </button>
                    ))}
                </div>
            )}

            <div className="bp-location-map-wrap">
                <div ref={mapElement} className="bp-location-map" role="application" aria-label="Interactive customer location map" />
                <div className="bp-location-map-hint">Click the map or drag the pin to adjust the exact location</div>
            </div>

            <label className="bp-location-address-label">
                Customer address {required ? "*" : ""}
                <textarea
                    rows="2"
                    required={required}
                    maxLength={2000}
                    value={address}
                    onChange={(event) => onChangeRef.current?.({
                        address: event.target.value,
                        latitude: hasCoordinates(latitude, longitude) ? Number(latitude) : null,
                        longitude: hasCoordinates(latitude, longitude) ? Number(longitude) : null,
                    })}
                    placeholder="Select a point on the map or enter the complete address manually"
                />
            </label>

            {addressBusy && <div className="bp-location-note">Finding the address for the selected pin…</div>}
            {mapError && <div className="bp-location-error">{mapError}</div>}
            {hasCoordinates(latitude, longitude) && (
                <div className="bp-location-coordinates">
                    <span>Selected coordinates</span>
                    <strong>{Number(latitude).toFixed(6)}, {Number(longitude).toFixed(6)}</strong>
                    <a href={`https://www.openstreetmap.org/?mlat=${latitude}&mlon=${longitude}#map=17/${latitude}/${longitude}`} target="_blank" rel="noreferrer">View on OpenStreetMap ↗</a>
                </div>
            )}
        </div>
    );
}
