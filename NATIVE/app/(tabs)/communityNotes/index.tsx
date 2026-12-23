import React, {useEffect, useState} from "react";
import {Pressable, ScrollView, StyleSheet, Text, View} from "react-native";

import {AgentInvitation, type Invitation} from "./_components/AgentInvitation";
import {ArrowRight} from "lucide-react-native";
import {HttpError} from "@/app/_utils/queryClient";
import {SafeAreaView} from "react-native-safe-area-context";
import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import {perk} from "@/app/_utils/colors";
import {router} from "expo-router";
import {toTitleCase, wardLabel} from "@/app/_utils/toTitleCase";
import {rememberStation} from "@/hooks/useStationInfo";
import {useAuthStore} from "@/app/_utils/auth/authStore";
import {handleUnauthorized} from "@/app/_utils/auth/handleUnauthorized";
import {useQuery} from "@tanstack/react-query";

interface IPollingCenterInfo {
    code: string;
    constituency: string;
    county: string;
    id: number;
    name: string;
    ward: string;
    /** The centre's site is outside its mapped ward; only a strict check near its pin counts. */
    is_outside_ward_boundary: boolean;
}

interface IPollingStation {
    code: string;
    date_created: string;
    date_modified: string;
    is_verified: boolean;
    registered_voters: number;
    stream_number: number;
}

const ElectionResultsApp = () => {
    const [pollingCenterInfo, setPollingCenterInfo] =
        useState<IPollingCenterInfo | null>(null);
    const [stations, setStations] = useState<IPollingStation[]>([]);

    // Invitations put off with "Not now", until the app restarts.
    const [laterIds, setLaterIds] = useState<Array<number>>([]);

    const {userToken} = useAuthStore();

    // A failed check leaves the streams in place, so nobody is kept from
    // uploading.
    const {data: invitations = [], refetch: refetchInvitations} = useQuery({
        queryKey: ["agent-invitations", userToken],
        queryFn: async ({signal}): Promise<Array<Invitation>> => {
            const response = await fetch(
                `${apiBaseURL}/api/results/agents/invitations/`,
                {headers: {Authorization: `Bearer ${userToken}`}, signal},
            );
            await handleUnauthorized(response);
            if (!response.ok) throw new HttpError(response.status);
            return (await response.json()).invitations;
        },
        enabled: Boolean(userToken),
        // Someone coming back from the SMS sees the invitation at once.
        staleTime: 0,
    });
    const invitation = invitations.find(({id}) => !laterIds.includes(id));

    useEffect(() => {
        if (!userToken) return;

        const fetchPollingCenter = async () => {
            try {
                const response = await fetch(
                    `${apiBaseURL}/api/stations/community-notes/polling-center-info/`,
                    {
                        method: "GET",
                        headers: {
                            "Content-Type": "application/json",
                            Authorization: `Bearer ${userToken}`,
                        },
                    },
                );
                if (await handleUnauthorized(response)) return;
                const data = await response.json();
                if (data && data.data) {
                    setPollingCenterInfo(data.data);
                    setStations(data.stations || []);
                }
            } catch (error) {
                console.error("Error fetching polling center info:", error);
            }
        };

        void fetchPollingCenter();
    }, [userToken]);

    const place = pollingCenterInfo
        ? [
              pollingCenterInfo.ward && wardLabel(pollingCenterInfo.ward),
              pollingCenterInfo.constituency &&
                  toTitleCase(pollingCenterInfo.constituency),
              pollingCenterInfo.county && toTitleCase(pollingCenterInfo.county),
          ].filter(Boolean)
        : [];

    if (invitation) {
        const putOff = () => setLaterIds(invitations.map(({id}) => id));
        return (
            <AgentInvitation
                key={invitation.id}
                invitation={invitation}
                onAccepted={putOff}
                onClosed={() => void refetchInvitations()}
                onLater={putOff}
            />
        );
    }

    return (
        <SafeAreaView style={styles.screen}>
            <ScrollView
                style={styles.scroll}
                contentContainerStyle={styles.content}
                showsVerticalScrollIndicator={false}
            >
                {pollingCenterInfo ? (
                    <View style={styles.centre}>
                        <Text
                            accessibilityRole="header"
                            style={styles.centreName}
                            numberOfLines={3}
                        >
                            {toTitleCase(pollingCenterInfo.name)}
                        </Text>
                        <Text style={styles.centrePlace}>{place.join(" · ")}</Text>
                    </View>
                ) : null}

                {stations.map((station) => (
                    <Pressable
                        key={station.code}
                        // Feedback on touch-down; the push happens on release.
                        style={({pressed}) => [
                            styles.stream,
                            pressed && styles.streamPressed,
                        ]}
                        onPress={() => {
                            if (pollingCenterInfo) {
                                rememberStation({
                                    code: station.code,
                                    polling_center: pollingCenterInfo.name,
                                    stream_number: station.stream_number,
                                    registered_voters: station.registered_voters,
                                    is_verified: station.is_verified,
                                    ward: pollingCenterInfo.ward,
                                    constituency: pollingCenterInfo.constituency,
                                    county: pollingCenterInfo.county,
                                    is_outside_ward_boundary:
                                        pollingCenterInfo.is_outside_ward_boundary,
                                });
                            }
                            router.navigate(`/communityNotes/${station.code}`);
                        }}
                        accessibilityRole="button"
                        accessibilityLabel={`Open stream ${station.stream_number}, ${station.registered_voters.toLocaleString()} registered voters`}
                    >
                        <View style={styles.streamText}>
                            <Text style={styles.streamName}>
                                Stream {station.stream_number}
                            </Text>
                            <Text style={styles.streamVoters} numberOfLines={1}>
                                {station.registered_voters.toLocaleString()}{" "}
                                voters ·{" "}
                                <Text style={styles.streamCode}>
                                    {station.code}
                                </Text>
                            </Text>
                        </View>
                        {/* Lime is the app's action colour: the round
                            button is what says the card opens. */}
                        <View style={styles.streamGo}>
                            <ArrowRight
                                size={20}
                                color={perk.limeInk}
                                strokeWidth={2.4}
                            />
                        </View>
                    </Pressable>
                ))}
            </ScrollView>
        </SafeAreaView>
    );
};

export default ElectionResultsApp;

const styles = StyleSheet.create({
    screen: {
        flex: 1,
        backgroundColor: perk.card,
    },
    scroll: {
        flex: 1,
    },
    content: {
        paddingHorizontal: 20,
        paddingTop: 20,
        // Clears the floating tab bar.
        paddingBottom: 132,
    },
    centre: {
        marginBottom: 28,
    },
    centreName: {
        fontFamily: "PublicSans-ExtraBold",
        fontSize: 34,
        lineHeight: 38,
        letterSpacing: -1,
        color: perk.ink,
    },
    centrePlace: {
        marginTop: 8,
        fontSize: 13,
        lineHeight: 18,
        color: perk.mute,
    },
    stream: {
        flexDirection: "row",
        alignItems: "center",
        gap: 12,
        backgroundColor: perk.surface,
        borderRadius: 16,
        paddingVertical: 14,
        paddingLeft: 18,
        paddingRight: 14,
        marginBottom: 8,
    },
    streamPressed: {
        backgroundColor: perk.paperVivid,
        transform: [{scale: 0.98}],
    },
    streamText: {
        flex: 1,
        minWidth: 0,
    },
    streamName: {
        fontSize: 17,
        lineHeight: 22,
        fontWeight: "800",
        letterSpacing: -0.2,
        color: perk.ink,
    },
    streamVoters: {
        marginTop: 2,
        fontSize: 14,
        lineHeight: 19,
        color: perk.mute,
        fontVariant: ["tabular-nums"],
    },
    streamCode: {
        fontFamily: "SpaceMono-Regular",
        fontSize: 12,
        letterSpacing: 0.2,
    },
    streamGo: {
        width: 40,
        height: 40,
        borderRadius: 20,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: perk.lime,
    },
});
