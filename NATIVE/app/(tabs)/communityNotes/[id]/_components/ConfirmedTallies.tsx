import {StyleSheet, Text, View} from "react-native";
import {Check} from "lucide-react-native";
import React from "react";

import {CandidateVotes} from "./CandidateVotes";
import {IPollingStationResult} from "@/app/types";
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
                    {index < tallies.length ? (
                        <View style={styles.confirmed}>
                            <View style={styles.badge}>
                                <Check size={14} color={perk.limeInk} strokeWidth={3} />
                            </View>
                            <Text style={styles.confirmedText}>
                                Supported by {tally.supports}
                            </Text>
                        </View>
                    ) : (
                        <View style={styles.caution}>
                            <Text style={styles.cautionText}>
                                {tally.supports.replace(". ", ".\n")}
                            </Text>
                        </View>
                    )}
                    <CandidateVotes results={tally.data} />
                    <VoteSummary
                        totalValidVotes={tally.data.reduce(
                            (sum, row) => sum + row.votes,
                            0,
                        )}
                        rejectedVotes={tally.rejected_votes}
                        disputedVotes={tally.disputed_votes}
                        registeredVoters={registeredVoters}
                    />
                </View>
            ))}
        </View>
    );
}

const styles = StyleSheet.create({
    wrapper: {
        paddingHorizontal: 20,
        paddingTop: 10,
    },
    note: {
        marginBottom: 16,
        fontSize: 15,
        lineHeight: 21,
        color: perk.ink,
    },
    tally: {
        gap: 20,
        marginBottom: 40,
    },
    confirmed: {
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "center",
        gap: 8,
    },
    badge: {
        width: 22,
        height: 22,
        borderRadius: 11,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: perk.lime,
    },
    confirmedText: {
        flexShrink: 1,
        fontSize: 16,
        lineHeight: 22,
        fontWeight: "700",
        color: perk.ink,
    },
    caution: {
        borderRadius: 14,
        paddingVertical: 10,
        paddingHorizontal: 14,
        backgroundColor: `${perk.yellow}66`,
    },
    cautionText: {
        textAlign: "center",
        fontSize: 14,
        lineHeight: 19,
        fontWeight: "600",
        color: perk.ink,
    },
});
