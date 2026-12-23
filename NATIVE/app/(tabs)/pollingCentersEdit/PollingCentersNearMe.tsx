import * as Location from "expo-location";

import {
    ActivityIndicator,
    Dimensions,
    FlatList,
    Platform,
    StyleSheet,
    Text,
    TouchableOpacity,
    View,
} from "react-native";
import Animated, {
    useAnimatedStyle,
    useSharedValue,
    withSpring,
} from "react-native-reanimated";
import {
    IPollingCenterFeature,
    Location as LocationType,
    Region as RegionType,
} from "./_types/Location";
import MapView, {Marker, PROVIDER_GOOGLE} from "react-native-maps";
import {Navigation, RefreshCw} from "lucide-react-native";
import React, {useEffect, useRef, useState} from "react";
import {windowHeight, windowWidth} from "@/app/_utils/device/screenDimensions";

import LocationEditDrawer from "./_components/LocationEditDrawer";
import LocationItem from "./_components/PollingCenterItem";
import LocationPin from "./_components/LocationPin";
import Slider from "@react-native-community/slider";
import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import {perk} from "@/app/_utils/colors";
import {updateLocation} from "./_utils/LocationService";
import {useSafeAreaInsets} from "react-native-safe-area-context";

const {height} = Dimensions.get("window");
const INITIAL_REGION = {
    latitude: -1.28949,
    longitude: 36.820599,
    latitudeDelta: 0.0922,
    longitudeDelta: 0.0421,
}; // centers on Parliament Road where our comrades were shot

const GOOGLE_MAPS_API_KEY = process.env.EXPO_PUBLIC_GOOGLE_MAPS_API_KEY;

export default function LocationsScreen() {
    // Inside a tab screen this includes the tab bar, which floats over the content.
    const insets = useSafeAreaInsets();

    const [locations, setLocations] = useState<IPollingCenterFeature[] | null>(null);

    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);
    const [refreshing, setRefreshing] = useState(false);
    const [selectedLocation, setSelectedLocation] =
        useState<IPollingCenterFeature | null>(null);
    const [userLocationFound, setUserLocationFound] = useState(false);

    const [editingLocation, setEditingLocation] =
        useState<IPollingCenterFeature | null>(null);
    const [region, setRegion] = useState<RegionType>(INITIAL_REGION);
    const [userLocation, setUserLocation] = useState<{
        latitude: number;
        longitude: number;
    } | null>(null);

    const [searchDistance, setSearchDistance] = useState(2000); // Default search distance in meters
    const [isDrawerVisible, setIsDrawerVisible] = useState(false);
    const [hasLocationPermission2, setHasLocationPermission2] = useState(false);

    const [searchQuery, setSearchQuery] = useState("");

    const mapRef = useRef<MapView>(null);

    const listHeight = useSharedValue(height * 0.45);
    const isDragging = useSharedValue(false);

    useEffect(() => {
        requestLocationPermission();
    }, []);

    useEffect(() => {
        if (userLocationFound) {
            let data = {
                username: "testuser",
                email: "testemail@test.com",
                latitude: userLocation?.latitude || null,
                longitude: userLocation?.longitude || null,
            };
            fetch(
                `${apiBaseURL}/api/stations/ward/polling-centers/${searchDistance}/pins/`,
                {
                    method: "POST",
                    headers: {
                        Accept: "application/json",
                        "Content-Type": "application/json",
                    },
                    body: JSON.stringify(data),
                },
            )
                .then((response) => response.json())
                .then((data) => {
                    console.log(JSON.stringify(data), "data from ward server");

                    if (data.error) {
                        console.log(
                            "Error fetching data from ward server:",
                            data.error,
                        );
                        setError(data.error);
                        setLoading(false);
                        setRefreshing(false);
                    }
                    if (data.features && data.features.length > 0) {
                        if (locations !== null) {
                            const existingKeys = new Set(
                                locations.map((loc) => loc.id),
                            );
                            const newFeatures = data.features.filter(
                                (feature: IPollingCenterFeature) =>
                                    !existingKeys.has(feature.id),
                            );
                            setLocations([...locations, ...newFeatures]);
                        } else {
                            setLocations(data.features);
                        }

                        setError(null);
                    }

                    setLoading(false);
                    setRefreshing(false);
                });
        }
    }, [userLocationFound, refreshing, searchDistance]);

    const requestLocationPermission = async () => {
        if (Platform.OS === "web") {
            try {
                navigator.geolocation.getCurrentPosition(
                    (position) => {
                        const {latitude, longitude} = position.coords;
                        setUserLocation({latitude, longitude});
                        setUserLocationFound(true);
                        setRegion({
                            latitude,
                            longitude,
                            latitudeDelta: 0.0922,
                            longitudeDelta: 0.0421,
                        });
                    },
                    (error) => console.log("Error getting location:", error),
                    {enableHighAccuracy: true, timeout: 15000, maximumAge: 10000},
                );
            } catch (error) {
                console.log("b. Error requesting location permission:", error);
            }
            return;
        }

        try {
            const {status} = await Location.requestForegroundPermissionsAsync();

            setHasLocationPermission2(status === "granted");
            if (status === "granted") {
                const location = await Location.getCurrentPositionAsync({});
                const {latitude, longitude} = location.coords;

                setUserLocation({latitude, longitude});
                setUserLocationFound(true);

                setRegion({
                    latitude,
                    longitude,
                    latitudeDelta: 0.0922,
                    longitudeDelta: 0.0421,
                });
            }
        } catch (error) {
            console.log("A. Error requesting location permission:", error);
        }
    };

    const handleRefresh = () => {
        setRefreshing(true);
    };

    const handleLocationSelect = (location: IPollingCenterFeature) => {
        setSelectedLocation(location);

        mapRef.current?.animateToRegion(
            {
                latitude: location?.geometry.coordinates[1],
                longitude: location?.geometry.coordinates[0],
                latitudeDelta: 0.01,
                longitudeDelta: 0.01,
            },
            500,
        );
    };

    const handleEditLocation = (location: IPollingCenterFeature) => {
        setEditingLocation(location);
        setIsDrawerVisible(true);
    };

    const handleSaveLocation = async (updatedLocation: LocationType) => {
        try {
            const savedLocation = await updateLocation(updatedLocation);

            setLocations((prevLocations) =>
                prevLocations.map((loc) =>
                    loc.id === savedLocation.id ? savedLocation : loc,
                ),
            );

            if (selectedLocation?.id === savedLocation.id) {
                setSelectedLocation(savedLocation);
            }

            return Promise.resolve();
        } catch (error) {
            console.error("Error saving location:", error);
            return Promise.reject(error);
        }
    };

    const handleUpdateCoordinates = (latitude: number, longitude: number) => {
        if (editingLocation) {
            // Create a new object to trigger re-render
            setEditingLocation({
                ...editingLocation,
                latitude,
                longitude,
            });

            mapRef.current?.animateToRegion(
                {
                    latitude,
                    longitude,
                    latitudeDelta: 0.01,
                    longitudeDelta: 0.01,
                },
                500,
            );
        }
    };

    const handleMarkerDragEnd = (e: any, locationId: string) => {
        const {latitude, longitude} = e.nativeEvent.coordinate;

        setLocations((prevLocations) =>
            prevLocations.map((loc) =>
                loc.id === locationId ? {...loc, latitude, longitude} : loc,
            ),
        );

        if (selectedLocation?.id === locationId) {
            setSelectedLocation((prev) =>
                prev ? {...prev, latitude, longitude} : null,
            );
        }

        if (editingLocation?.id === locationId) {
            setEditingLocation((prev) =>
                prev ? {...prev, latitude, longitude} : null,
            );
        }
    };

    const goToUserLocation = () => {
        if (userLocation) {
            mapRef.current?.animateToRegion(
                {
                    latitude: userLocation.latitude,
                    longitude: userLocation.longitude,
                    latitudeDelta: 0.01,
                    longitudeDelta: 0.01,
                },
                500,
            );
        }
    };

    const listAnimatedStyle = useAnimatedStyle(() => {
        return {
            height: isDragging.value
                ? listHeight.value
                : withSpring(listHeight.value, {damping: 20}),
        };
    });

    const handleListDrag = (e: any) => {
        const newHeight = Math.max(
            height * 0.2,
            Math.min(height * 0.8, e.nativeEvent.locationY), // Max height
        );

        listHeight.value = newHeight;
    };

    if (loading && !refreshing) {
        return (
            <View style={styles.loadingContainer}>
                <ActivityIndicator size="large" color={perk.ink} />
                <Text style={styles.loadingText}>Loading locations...</Text>
            </View>
        );
    }

    return (
        <View style={styles.container}>
            {/* Map View */}
            <View style={styles.mapContainer}>
                <View
                    style={{
                        position: "absolute",
                        top: 24,
                        left: 0,
                        right: 0,
                        alignItems: "center",
                        zIndex: 20,
                        pointerEvents: "box-none",
                    }}
                >
                    <View
                        style={{
                            backgroundColor: perk.card,
                            borderRadius: 16,
                            paddingHorizontal: 20,
                            paddingVertical: 12,
                            shadowColor: perk.ink,
                            shadowOffset: {width: 0, height: 2},
                            shadowOpacity: 0.12,
                            shadowRadius: 8,
                            elevation: 4,
                            flexDirection: "row",
                            alignItems: "center",
                            minWidth: 220,
                        }}
                    >
                        <Text
                            style={{
                                fontWeight: "600",
                                color: perk.ink,
                                marginRight: 12,
                            }}
                        >
                            Search Radius
                        </Text>
                        <Text
                            style={{
                                fontWeight: "500",
                                color: perk.ink,
                                marginRight: 8,
                            }}
                        >
                            {(searchDistance / 1000).toFixed(1)} km
                        </Text>
                    </View>
                    <View
                        style={{
                            width: 240,
                            marginTop: 8,
                            backgroundColor: perk.surface,
                            borderRadius: 8,
                            paddingHorizontal: 12,
                            paddingVertical: 8,
                        }}
                    >
                        <View style={{flexDirection: "row", alignItems: "center"}}>
                            <Text style={{color: perk.mute, fontSize: 12, width: 32}}>
                                0.5
                            </Text>
                            <Slider
                                style={{flex: 1, marginHorizontal: 8}}
                                minimumValue={500}
                                maximumValue={10000}
                                step={100}
                                value={searchDistance}
                                minimumTrackTintColor={perk.ink}
                                maximumTrackTintColor={perk.mute2}
                                thumbTintColor={perk.ink}
                                onValueChange={setSearchDistance}
                                onSlidingComplete={() => {
                                    setRefreshing(true);
                                }}
                            />
                            <Text
                                style={{
                                    color: perk.mute,
                                    fontSize: 12,
                                    width: 32,
                                    textAlign: "right",
                                }}
                            >
                                10
                            </Text>
                        </View>
                        <Text
                            style={{
                                color: perk.mute,
                                fontSize: 11,
                                textAlign: "center",
                                marginTop: 2,
                            }}
                        >
                            Drag to adjust radius (km)
                        </Text>
                    </View>
                </View>

                <MapView
                    ref={mapRef}
                    style={styles.map}
                    provider={Platform.OS === "ios" ? undefined : PROVIDER_GOOGLE}
                    initialRegion={region}
                    showsUserLocation={hasLocationPermission2}
                    showsMyLocationButton={false}
                    mapType="standard"
                >
                    {locations !== null &&
                        locations !== undefined &&
                        locations.map((location) => (
                            <Marker
                                key={location.id}
                                coordinate={{
                                    latitude: location?.geometry.coordinates[1],
                                    longitude: location?.geometry.coordinates[0],
                                }}
                            >
                                <LocationPin
                                    location={location}
                                    selected={
                                        selectedLocation?.properties.name ===
                                        location.properties.name
                                    }
                                />
                            </Marker>
                        ))}
                </MapView>

                {/* Map Controls */}
                <View style={[styles.mapControls, {bottom: insets.bottom + 16}]}>
                    <TouchableOpacity
                        style={styles.mapControlButton}
                        onPress={goToUserLocation}
                    >
                        <Navigation size={20} color={perk.ink} />
                    </TouchableOpacity>

                    <TouchableOpacity
                        style={styles.mapControlButton}
                        onPress={handleRefresh}
                    >
                        <RefreshCw size={20} color={perk.ink} />
                    </TouchableOpacity>
                </View>

                {/* Search Bar
                <TouchableOpacity style={styles.searchBar}>
                    <Search size={20} color={perk.mute} />
                    <Text style={styles.searchPlaceholder}>Search locations...</Text>
                </TouchableOpacity> */}
            </View>

            {/* List Container */}
            <Animated.View style={[styles.listContainer, listAnimatedStyle]}>
                {/* Drag Handle */}
                <View style={styles.dragHandleContainer}>
                    <TouchableOpacity
                        style={styles.dragHandle}
                        onPanResponderMove={handleListDrag}
                    />
                </View>

                <Text style={styles.listTitle}>Locations</Text>

                <Text
                    style={{
                        marginLeft: 16,
                    }}
                >
                    {locations && locations.length > 0
                        ? `Found ${locations.length} locations`
                        : "No locations found"}
                </Text>

                {error ? (
                    <View style={styles.loadingContainer}>
                        <Text style={styles.loadingText}>{error}</Text>
                    </View>
                ) : (
                    <FlatList
                        data={locations}
                        keyExtractor={(item) => item.id.toString()}
                        renderItem={({item}) => (
                            <LocationItem
                                location={item}
                                onPress={() => handleLocationSelect(item)}
                                onEdit={() => handleEditLocation(item)}
                            />
                        )}
                        refreshing={refreshing}
                        onRefresh={handleRefresh}
                        contentContainerStyle={styles.listContent}
                        showsVerticalScrollIndicator={false}
                    />
                )}
            </Animated.View>

            {/* Edit Drawer */}
            {isDrawerVisible && (
                <View style={styles.drawerContainer}>
                    <LocationEditDrawer
                        location={editingLocation}
                        GOOGLE_MAPS_API_KEY={GOOGLE_MAPS_API_KEY}
                        visible={isDrawerVisible}
                        onClose={() => {
                            setIsDrawerVisible(false);
                            setEditingLocation(null);
                        }}
                        onSave={handleSaveLocation}
                        onUpdateCoordinates={handleUpdateCoordinates}
                    />
                </View>
            )}
        </View>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        width: windowWidth,
        backgroundColor: perk.card,
    },
    loadingContainer: {
        flex: 1,
        width: windowWidth,
        justifyContent: "center",
        alignItems: "center",
        backgroundColor: perk.card,
    },
    loadingText: {
        marginTop: 16,
        fontSize: 16,
        color: perk.mute,
    },
    mapContainer: {
        flex: 1,
        position: "relative",
    },
    map: {
        ...StyleSheet.absoluteFillObject,
    },
    mapControls: {
        position: "absolute",
        right: 16,
        alignItems: "center",
    },
    mapControlButton: {
        backgroundColor: perk.card,
        width: 44,
        height: 44,
        borderRadius: 22,
        justifyContent: "center",
        alignItems: "center",
        marginBottom: 12,
        shadowColor: perk.ink,
        shadowOffset: {width: 0, height: 2},
        shadowOpacity: 0.1,
        shadowRadius: 4,
        elevation: 2,
    },
    searchBar: {
        position: "absolute",
        top: 60,
        left: 16,
        right: 16,
        backgroundColor: perk.card,
        borderRadius: 8,
        paddingHorizontal: 16,
        paddingVertical: 12,
        flexDirection: "row",
        alignItems: "center",
        shadowColor: perk.ink,
        shadowOffset: {width: 0, height: 2},
        shadowOpacity: 0.1,
        shadowRadius: 4,
        elevation: 2,
    },
    searchPlaceholder: {
        marginLeft: 12,
        fontSize: 16,
        color: perk.mute,
    },
    listContainer: {
        backgroundColor: perk.card,
        borderTopLeftRadius: 20,
        borderTopRightRadius: 20,
        shadowColor: perk.ink,
        shadowOffset: {width: 0, height: -4},
        shadowOpacity: 0.1,
        shadowRadius: 5,
        elevation: 5,
        zIndex: 10,
        height: height * 0.45,
    },
    dragHandleContainer: {
        alignItems: "center",
        paddingVertical: 8,
    },
    dragHandle: {
        width: 40,
        height: 5,
        backgroundColor: perk.mute2,
        borderRadius: 2.5,
    },
    listTitle: {
        fontSize: 18,
        fontWeight: "600",
        color: perk.ink,
        marginHorizontal: 16,
        marginVertical: 12,
    },
    listContent: {
        paddingBottom: 24,
    },
    drawerContainer: {
        position: "absolute",
        bottom: 0,
        left: 0,
        right: 0,
        height: 0.95 * windowHeight,
        zIndex: 20,
    },
});
