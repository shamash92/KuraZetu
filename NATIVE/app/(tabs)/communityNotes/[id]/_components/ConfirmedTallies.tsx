import {Dimensions, StyleSheet, Text, View} from "react-native";
import React from "react";

import {IPollingStationResult} from "@/app/types";
import {ResultsTable} from "./ResultsTable";
import {VoteSummary} from "./VoteSummary";
import {ZoomableImage} from "./ZoomableImage";
import {perk} from "@/app/_utils/colors";

const windowHeight = Dimensions.get("window").height;

/** A tally with at least two independent supports. */
export type ConfirmedTally = {
    /** The number and kind of its supports, e.g. "2 people". */
    supports: string;
    data: IPollingStationResult[];
    rejected_votes: number;
    disputed_votes: number;
    /** Each supporting photo, a copy with no metadata. */
    photos: string[];
};

export type ResultState =
    | "no_result"
    | "waiting"
    | "confirmed"
    | "different_reading"
    | "contested";

/**
 * Every confirmed tally of a station and race with what supports it. When
 * contested they follow one another and none is marked as the winner.
 */
export function ConfirmedTallies({
    tallies,
    state,
    levelLabel,
    registeredVoters,
    token,
}: {
    tallies: ConfirmedTally[];
    state: ResultState;
    levelLabel: string;
    registeredVoters: number;
    token: string;
}) {
    return (
        <View style={styles.wrapper}>
            {state === "different_reading" ? (
                <Text style={styles.note}>A different reading was received.</Text>
            ) : null}
            {state === "contested" ? (
                <Text style={styles.note}>
                    Uploads support {tallies.length} different tallies. Each is shown
                    with what supports it.
                </Text>
            ) : null}
            {tallies.map((tally, index) => (
                <View key={index} style={styles.tally}>
                    <Text style={styles.supports}>Supported by {tally.supports}</Text>
                    <ResultsTable
                        results={tally.data}
                        title={`${levelLabel} Election Results`}
                    />
                    <VoteSummary
                        totalValidVotes={tally.data.reduce(
                            (sum, row) => sum + row.votes,
                            0,
                        )}
                        rejectedVotes={tally.rejected_votes}
                        disputedVotes={tally.disputed_votes}
                        rejectedObjectedTo={0}
                        registeredVoters={registeredVoters}
                    />
                    {tally.photos.map((photo) => (
                        <View key={photo} style={styles.photo}>
                            <ZoomableImage
                                uri={photo}
                                headers={{Authorization: `Bearer ${token}`}}
                            />
                        </View>
                    ))}
                </View>
            ))}
        </View>
    );
}

const styles = StyleSheet.create({
    wrapper: {
        paddingHorizontal: 8,
        paddingTop: 8,
    },
    note: {
        marginHorizontal: 12,
        marginBottom: 8,
        fontSize: 15,
        lineHeight: 21,
        color: perk.ink,
    },
    tally: {
        marginBottom: 24,
    },
    supports: {
        marginHorizontal: 12,
        marginBottom: 8,
        fontSize: 15,
        fontWeight: "700",
        color: perk.ink,
    },
    photo: {
        height: 0.5 * windowHeight,
        marginTop: 12,
    },
});
