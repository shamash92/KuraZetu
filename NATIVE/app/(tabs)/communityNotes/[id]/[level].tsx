import {
    ActivityIndicator,
    Pressable,
    ScrollView,
    StyleSheet,
    Text,
    View,
} from "react-native";
import {GalleryVertical, ListOrdered} from "lucide-react-native";
import React, {useEffect, useState} from "react";

import {AddFormModal} from "./_components/AddFormModal";
import {ConfirmedTallies, ConfirmedTally, ResultState} from "./_components/ConfirmedTallies";
import {EmptyResults} from "./_components/EmptyResults";
import {IPollingStationResult, TLevelTabs} from "@/app/types";
import {RESULTS_FORMS} from "@/components/resultsForm";
import {StationUploadList, StationUploads} from "./_components/StationUploads";
import {UploadFeed} from "./_components/UploadFeed";
import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import {perk} from "@/app/_utils/colors";
import {useAuthStore} from "@/app/_utils/auth/authStore";
import {handleUnauthorized} from "@/app/_utils/auth/handleUnauthorized";
import {Redirect, Stack, useLocalSearchParams} from "expo-router";
import {useSafeAreaInsets} from "react-native-safe-area-context";
import {toTitleCase} from "@/app/_utils/toTitleCase";
import {useStationInfo} from "@/hooks/useStationInfo";

const LEVEL_LABELS: Record<TLevelTabs, string> = {
    president: "Presidential",
    governor: "Governor",
    senator: "Senator",
    womanRep: "Woman Rep",
    mp: "MP",
    mca: "MCA",
};

/** A request with no answer by then is treated as failed, with Try again. */
const LOAD_TIMEOUT_MS = 20_000;

export default function LevelResultsScreen() {
    // Inside a tab screen this includes the tab bar, which floats over the content.
    const insets = useSafeAreaInsets();

    const [addModalVisible, setAddModalVisible] = useState(false);
    // The form screens set up the camera, so each is built only once it is
    // first opened, and kept so it can slide away when closed.
    const [addMounted, setAddMounted] = useState(false);

    // Null until the station answers, so a slow request is not read as "none".
    const [results, setResults] = useState<IPollingStationResult[] | null>(null);
    // Every confirmed tally; more than one when contested.
    const [tallies, setTallies] = useState<ConfirmedTally[]>([]);
    const [tagged, setTagged] = useState<ConfirmedTally[]>([]);
    const [resultState, setResultState] = useState<ResultState>("no_result");
    // Someone's upload can count here but is not confirmed yet.
    const [waiting, setWaiting] = useState(false);
    // Every upload here the person may see: their own first, then others'.
    const [uploads, setUploads] = useState<StationUploadList | null>(null);
    // The upload the person agrees with when the form opens; null to type.
    const [retakeOf, setRetakeOf] = useState<string | null>(null);
    const [agreeWith, setAgreeWith] = useState<string | null>(null);
    // A request that did not come back is not the same as a station with no tally.
    const [failed, setFailed] = useState(false);
    const [attempt, setAttempt] = useState(0);
    // A confirmed tally shows by default; the uploaded forms are one tap away.
    const [showForms, setShowForms] = useState(false);
    // A tap on an uploaded form shows the photo alone.
    const [bare, setBare] = useState(false);

    const station = useStationInfo();

    const {userToken} = useAuthStore();

    const {id, level: levelParam} = useLocalSearchParams<{
        id: string;
        level: string;
    }>();
    const level = levelParam in LEVEL_LABELS ? (levelParam as TLevelTabs) : null;

    useEffect(() => {
        if (!level) {
            return;
        }

        if (!id) {
            return;
        }

        if (!userToken) {
            return;
        }

        const fetchStationResults = async () => {
            setFailed(false);
            const abort = new AbortController();
            const timer = setTimeout(() => abort.abort(), LOAD_TIMEOUT_MS);
            try {
                const request = {
                    headers: {Authorization: `Bearer ${userToken}`},
                    signal: abort.signal,
                };
                const station = encodeURIComponent(id);
                const [response, uploadsResponse] = await Promise.all([
                    fetch(
                        `${apiBaseURL}/api/results/polling-station/${station}/results/${level}/`,
                        request,
                    ),
                    fetch(
                        `${apiBaseURL}/api/results/polling-station/${station}/uploads/${level}/`,
                        request,
                    ),
                ]);
                if (await handleUnauthorized(response)) return;
                if (!response.ok || !uploadsResponse.ok) {
                    setFailed(true);
                    return;
                }
                const data = await response.json();

                setUploads(await uploadsResponse.json());
                setResults(data["data"] ?? []);
                setTallies(data["tallies"] ?? []);
                setTagged(data["tagged"] ?? []);
                setResultState(data["state"] ?? "no_result");
                setWaiting(data["waiting"] === true);
            } catch (error) {
                console.error("Error fetching polling station results:", error);
                setFailed(true);
            } finally {
                clearTimeout(timer);
            }
        };

        fetchStationResults();
    }, [id, userToken, addModalVisible, level, attempt]);

    if (!level) {
        return <Redirect href={`/communityNotes/${id}`} />;
    }

    const levelLabel = LEVEL_LABELS[level];
    // A confirmed tally, or an approved agent's tagged upload, to show.
    const shown = tallies.length > 0 || tagged.length > 0;

    const own = uploads?.uploads.find((upload) => upload.mine);
    const retake = own?.mine ? own.retake : null;
    const openForm = (uploadId: string | null, replacement: string | null = null) => {
        setRetakeOf(replacement);
        setAgreeWith(uploadId);
        setAddMounted(true);
        setAddModalVisible(true);
    };

    const viewTabs = uploads?.uploads.length && userToken ? (
        <View style={showForms ? styles.viewTabsDark : null}>
            <View
                style={[styles.viewTabs, showForms && styles.viewTabsTrackDark]}
                accessibilityRole="tablist"
            >
                {[
                    {label: "Results", forms: false, Icon: ListOrdered},
                    {label: "Uploaded forms", forms: true, Icon: GalleryVertical},
                ].map(({label, forms, Icon}) => {
                    const on = showForms === forms;
                    const color = on
                        ? showForms
                            ? perk.ink
                            : perk.paper
                        : showForms
                          ? perk.mute2
                          : perk.mute;
                    return (
                        <Pressable
                            key={label}
                            style={[
                                styles.viewTab,
                                on && (showForms ? styles.viewTabOnDark : styles.viewTabOn),
                            ]}
                            onPress={() => setShowForms(forms)}
                            accessibilityRole="tab"
                            accessibilityState={{selected: on}}
                        >
                            <Icon size={16} color={color} strokeWidth={2.4} />
                            <Text style={[styles.viewTabText, {color}]}>{label}</Text>
                        </Pressable>
                    );
                })}
            </View>
        </View>
    ) : null;

    const stationHeader = station ? (
        <View style={styles.stationHeader}>
            <Text style={styles.stationName} numberOfLines={2}>
                {toTitleCase(station.polling_center)}
            </Text>
            <Text style={styles.stationMeta} numberOfLines={1}>
                Stream {station.stream_number} ·{" "}
                {station.registered_voters.toLocaleString()} voters ·{" "}
                <Text style={styles.stationCode}>{station.code}</Text>
            </Text>
        </View>
    ) : null;

    return (
        <View
            style={{
                flex: 1,
                backgroundColor: perk.card,
            }}
        >
            {addMounted && (
                <AddFormModal
                    visible={addModalVisible}
                    onClose={() => {
                        setRetakeOf(null);
                        setAddModalVisible(false);
                    }}
                    retakeOf={retakeOf}
                    level={level}
                    agreeWith={agreeWith}
                />
            )}

            {/* The navigation bar names the race. */}
            <Stack.Screen options={{headerTitle: `${levelLabel} results`}} />

            {retake && own && !bare && userToken ? (
                <View style={styles.retake}>
                    <Text style={styles.stationMeta}>
                        A reviewer could not read {retake.part === "whole" ? "your photo" : retake.part === "figures" ? "the candidate figures" : "the totals"}.
                    </Text>
                    {retake.blocked ? (
                        <Text style={styles.stationMeta}>Your photo is linked to other evidence and must stay available for review.</Text>
                    ) : (
                        <Pressable accessibilityRole="button" onPress={() => openForm(null, own.id)}
                            style={({pressed}) => [styles.retry, pressed && {opacity: 0.7}]}>
                            <Text style={styles.retryLabel}>Retake photo with the same figures</Text>
                        </Pressable>
                    )}
                </View>
            ) : null}

            {!results && !failed ? (
                <>
                    {stationHeader}
                    <ActivityIndicator style={styles.loading} color={perk.mute} />
                </>
            ) : null}

            {failed && !results ? (
                <>
                    {stationHeader}
                    <View style={styles.failed}>
                        <Text style={styles.failedTitle} accessibilityRole="header">
                            Could not load {levelLabel} results
                        </Text>
                        <Text style={styles.failedBody}>
                            The request did not go through. Check your connection and
                            try again.
                        </Text>
                        <Pressable
                            style={({pressed}) => [
                                styles.retry,
                                pressed && styles.retryPressed,
                            ]}
                            onPress={() => setAttempt((count) => count + 1)}
                            accessibilityRole="button"
                        >
                            <Text style={styles.retryLabel}>Try again</Text>
                        </Pressable>
                    </View>
                </>
            ) : null}

            {results && !shown && uploads?.uploads.length && userToken ? (
                <StationUploads
                    list={uploads}
                    levelLabel={levelLabel}
                    token={userToken}
                    header={stationHeader}
                    bottomOffset={insets.bottom + 16}
                    onAgree={(uploadId) => {
                        setAgreeWith(uploadId);
                        setAddMounted(true);
                        setAddModalVisible(true);
                    }}
                    onDisagree={() => {
                        setAgreeWith(null);
                        setAddMounted(true);
                        setAddModalVisible(true);
                    }}
                />
            ) : null}

            {results && !shown && !uploads?.uploads.length ? (
                <>
                    {stationHeader}
                    <EmptyResults
                        levelLabel={levelLabel}
                        formName={RESULTS_FORMS[level].name}
                        waiting={waiting}
                        bottomOffset={insets.bottom + 16}
                        onAdd={() => {
                            setAgreeWith(null);
                            setAddMounted(true);
                            setAddModalVisible(true);
                        }}
                    />
                </>
            ) : null}

            {shown && showForms && uploads && userToken ? (
                <>
                    {bare ? null : viewTabs}
                    <UploadFeed
                        list={uploads}
                        token={userToken}
                        bottomOffset={insets.bottom + 16}
                        bare={bare}
                        onToggleBare={() => setBare((value) => !value)}
                        onAgree={openForm}
                        onDisagree={() => openForm(null)}
                    />
                </>
            ) : null}

            {shown && userToken && !showForms ? (
                <>
                    <ScrollView
                        showsVerticalScrollIndicator={false}
                        contentContainerStyle={{paddingBottom: insets.bottom + 16}}
                    >
                        {stationHeader}
                        {viewTabs}
                        <ConfirmedTallies
                            tallies={tallies}
                            tagged={tagged}
                            state={resultState}
                            registeredVoters={station?.registered_voters ?? 0}
                        />
                    </ScrollView>
                </>
            ) : null}
        </View>
    );
}

const styles = StyleSheet.create({
    retake: {backgroundColor: perk.surface, padding: 16, gap: 8},
    viewTabs: {
        flexDirection: "row",
        marginHorizontal: 16,
        marginTop: 12,
        marginBottom: 4,
        padding: 4,
        borderRadius: 999,
        backgroundColor: perk.surface,
    },
    viewTabsDark: {
        backgroundColor: perk.ink,
        paddingBottom: 8,
    },
    viewTabsTrackDark: {
        backgroundColor: perk.inkSoft,
    },
    viewTab: {
        flex: 1,
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "center",
        gap: 6,
        height: 40,
        borderRadius: 999,
    },
    viewTabText: {
        fontSize: 14,
        fontWeight: "700",
    },
    viewTabOn: {
        backgroundColor: perk.ink,
    },
    viewTabOnDark: {
        backgroundColor: perk.paper,
    },
    stationHeader: {
        paddingHorizontal: 20,
        paddingTop: 8,
        paddingBottom: 18,
        borderBottomWidth: StyleSheet.hairlineWidth,
        borderBottomColor: perk.rule16,
    },
    stationName: {
        fontSize: 17,
        lineHeight: 22,
        fontWeight: "700",
        letterSpacing: -0.2,
        color: perk.ink,
    },
    stationMeta: {
        marginTop: 2,
        fontSize: 14,
        lineHeight: 19,
        color: perk.mute,
        fontVariant: ["tabular-nums"],
    },
    stationCode: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 12,
        letterSpacing: 0.2,
    },
    loading: {
        marginTop: 36,
    },
    failed: {
        paddingHorizontal: 20,
        paddingTop: 36,
        alignItems: "flex-start",
    },
    failedTitle: {
        fontSize: 28,
        lineHeight: 32,
        fontWeight: "900",
        letterSpacing: -0.9,
        color: perk.ink,
    },
    failedBody: {
        marginTop: 8,
        maxWidth: 320,
        fontSize: 16,
        lineHeight: 23,
        color: perk.mute,
    },
    retry: {
        marginTop: 20,
        height: 48,
        borderRadius: 24,
        paddingHorizontal: 22,
        justifyContent: "center",
        backgroundColor: perk.ink,
    },
    retryPressed: {
        backgroundColor: perk.inkSoft,
        transform: [{scale: 0.97}],
    },
    retryLabel: {
        fontSize: 15,
        fontWeight: "700",
        color: perk.paper,
    },
});
