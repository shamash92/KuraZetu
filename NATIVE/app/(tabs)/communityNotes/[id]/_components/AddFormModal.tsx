import {Alert} from "react-native";
import {useRef, useState} from "react";
import {useQuery, useQueryClient} from "@tanstack/react-query";

import {
    ResultsFormAgreement,
    ResultsFormCandidate,
    ResultsFormCapture,
} from "@/components/resultsForm";
import {voteLimit} from "@/components/resultsForm/entry/voteCount";
import {
    UploadOutcome,
    newUploadKey,
    submitAgreement,
    enterAgain,
    moveToPrintedStream,
    uploadResultsForm,
} from "@/components/resultsForm/upload/uploadResultsForm";
import type {DeviceFix} from "@/components/resultsForm/upload/deviceFix";
import {TLevelTabs} from "@/app/types";
import {apiBaseURL} from "@/app/_utils/apiBaseURL";
import {useAuthStore} from "@/app/_utils/auth/authStore";
import {handleUnauthorized} from "@/app/_utils/auth/handleUnauthorized";
import {querySettings, stationQueryKeys} from "@/app/_utils/queryClient";
import {
    fetchStationAspirants,
    invalidateStationLevelResults,
} from "@/app/_utils/stationResultsQueries";
import {toTitleCase} from "@/app/_utils/toTitleCase";
import {useStationInfo} from "@/hooks/useStationInfo";
import {router, useLocalSearchParams} from "expo-router";

interface AddFormModalProps {
    visible: boolean;
    onClose: () => void;
    level: TLevelTabs;
    /** The earlier upload the person agrees with; null to type the results. */
    agreeWith?: string | null;
    retakeOf?: string | null;
}

export function AddFormModal({
    visible,
    onClose,
    level,
    agreeWith = null,
    retakeOf = null,
}: AddFormModalProps) {
    const queryClient = useQueryClient();
    const {userToken} = useAuthStore();
    const {id} = useLocalSearchParams();
    const stationId = Array.isArray(id) ? id[0] : (id ?? "");
    const station = useStationInfo();

    const {data: candidates = []} = useQuery({
        ...querySettings.aspirants,
        queryKey: stationQueryKeys.aspirants(stationId, level),
        queryFn: ({signal}) =>
            fetchStationAspirants({
                apiBaseURL,
                stationId,
                level,
                token: userToken!,
                signal,
                onUnauthorized: handleUnauthorized,
            }),
        enabled: visible && Boolean(userToken && stationId),
    });

    const formCandidates: ResultsFormCandidate[] = candidates.map((candidate) => ({
        key: String(candidate.id),
        name: candidate.full_name ?? `${candidate.first_name} ${candidate.last_name}`,
        party: candidate.party,
    }));

    // One key per photo: tapping Submit again after a lost connection sends
    // the same key, and the server stores the upload once.
    const uploadKey = useRef<{image: string; key: string} | null>(null);
    const [uploading, setUploading] = useState(false);

    const keyFor = (image: string) => {
        if (uploadKey.current?.image !== image) {
            uploadKey.current = {image, key: newUploadKey()};
        }
        return uploadKey.current.key;
    };

    const tell = (outcome: UploadOutcome) => {
        if (outcome.kind === "stored" && stationId) {
            void invalidateStationLevelResults(queryClient, stationId, level);
        }
        if (outcome.kind === "stored" && outcome.contradicted && userToken) {
            const {uploadId, message, warning} = outcome.contradicted;
            const startAgain = async () => {
                const withdrawn = await enterAgain(userToken, uploadId);
                if (withdrawn && stationId) {
                    void invalidateStationLevelResults(queryClient, stationId, level);
                }
                Alert.alert(
                    withdrawn ? "Ready to enter again" : "Not sent",
                    withdrawn
                        ? "Take the photo again and type the figures."
                        : "Check your connection and try again.",
                );
            };
            Alert.alert(
                "Check your entry",
                `${message} It will not count unless a reviewer reads the same figures.\n\n${warning}`,
                [
                    {text: "Enter again", onPress: () => void startAgain()},
                    {text: "Leave it for a reviewer", style: "cancel"},
                ],
            );
            onClose();
        } else if (outcome.kind === "stored" && outcome.moveTo && userToken) {
            const {uploadId, stream} = outcome.moveTo;
            const move = async () => {
                const error = await moveToPrintedStream(userToken, uploadId);
                if (!error && stationId) {
                    void invalidateStationLevelResults(queryClient, stationId, level);
                }
                Alert.alert(
                    error ? "Not moved" : "Moved",
                    error ?? `Your form is filed under Stream ${stream}.`,
                );
            };
            Alert.alert(
                "Uploaded, but it cannot count",
                `The QR code on this form is for Stream ${stream} at this centre, so it cannot count here.`,
                [
                    {text: "Not now", style: "cancel"},
                    {text: `File under Stream ${stream}`, onPress: () => void move()},
                ],
            );
            onClose();
        } else if (outcome.kind === "stored") {
            Alert.alert(
                outcome.countable ? "Uploaded" : "Uploaded, but it cannot count",
                outcome.message ?? "Your results form was uploaded.",
            );
            onClose();
        } else if (outcome.kind === "refused") {
            Alert.alert("Not uploaded", outcome.message);
        } else if (outcome.kind === "failed") {
            Alert.alert("Not uploaded", "Check your connection and tap Submit again.");
        }
    };

    const handleAgree = ({
        image,
        qualityChecked,
        fix,
        capturedAt,
        checkId,
    }: ResultsFormAgreement) => {
        if (!userToken || uploading) return;
        const key = keyFor(image);
        setUploading(true);
        void submitAgreement({token: userToken, checkId, qualityChecked, key, fix, capturedAt})
            .then(tell)
            .finally(() => setUploading(false));
    };

    const handleSubmit = ({
        image,
        qualityChecked,
        votes,
        rejectedVotes,
        disputedVotes,
        fix,
        capturedAt,
        checkId,
    }: {
        image: string;
        qualityChecked: boolean;
        votes: Record<string, number>;
        rejectedVotes: number;
        disputedVotes: number;
        total: number;
        fix: DeviceFix | null;
        capturedAt: string | null;
        checkId: string | null;
    }) => {
        const tally = Object.fromEntries(
            candidates.map((candidate) => [
                String(candidate.id),
                votes[String(candidate.id)],
            ]),
        );
        const key = keyFor(image);

        // Submit takes three taps, so a stray tap does not send an upload.
        const send = async () => {
            if (!userToken) return;

            setUploading(true);
            const outcome = await uploadResultsForm({
                token: userToken,
                stationCode: stationId,
                retakeOf,
                race: level,
                image,
                qualityChecked,
                votes: tally,
                rejectedVotes,
                disputedVotes,
                key,
                fix,
                capturedAt,
                checkId,
            }).finally(() => setUploading(false));
            tell(outcome);
        };
        void send();
    };

    return (
        <ResultsFormCapture
            visible={visible}
            onClose={onClose}
            title={retakeOf ? "Retake results photo" : agreeWith ? "Agree" : "Submit results"}
            candidates={formCandidates}
            level={level}
            stationCode={stationId}
            onChooseStream={() => router.dismissTo("/communityNotes")}
            maxVotes={voteLimit(station?.registered_voters)}
            readsPhoto
            agreeWith={agreeWith}
            onAgree={handleAgree}
            place={
                station?.location_check
                    ? {
                          check: station.location_check,
                          centreName: toTitleCase(station.polling_center),
                          wardName: station.ward ? toTitleCase(station.ward) : null,
                      }
                    : undefined
            }
            submitting={uploading}
            onSubmit={handleSubmit}
        />
    );
}
