import {StyleSheet, Text, View} from "react-native";
import React from "react";

import {IPollingStationResult} from "@/app/types";
import {ResultsTable} from "./ResultsTable";
import {VoteSummary} from "./VoteSummary";
import {perk} from "@/app/_utils/colors";

/** A tally with at least two independent supports. */
export type ConfirmedTally = {
    /** The number and kind of its supports, e.g. "2 people". */
    supports: string;
    data: IPollingStationResult[];
    rejected_votes: number;
    disputed_votes: number;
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
    tagged,
    state,
    registeredVoters,
}: {
    tallies: ConfirmedTally[];
    /** Approved agents' uploads not yet confirmed, each with its tag. */
    tagged: ConfirmedTally[];
    state: ResultState;
    registeredVoters: number;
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
            {[...tallies, ...tagged].map((tally, index) => (
                <View key={index} style={styles.tally}>
                    <ResultsTable
                        results={tally.data}
                        title={
                            index < tallies.length
                                ? `Supported by ${tally.supports}`
                                : tally.supports
                        }
                        confirmed={index < tallies.length}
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
});
