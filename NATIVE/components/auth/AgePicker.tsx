import React, {useState} from "react";
import {Modal, Platform, StyleSheet, Text, TouchableOpacity, View} from "react-native";
import {Picker} from "@expo/ui/community/picker";
import {ChevronDown} from "lucide-react-native";
import {SafeAreaView} from "react-native-safe-area-context";

import {signupAges} from "@/app/_utils/auth/signupAges";
import {perk} from "@/app/_utils/colors";
import {FieldError} from "./signupFields";

const ageItems = signupAges.map((age) => (
    <Picker.Item
        key={age}
        label={age}
        value={age}
        color={Platform.OS === "ios" ? perk.ink : undefined}
    />
));

export function AgePicker({value, error, onChange, onOpen}: {
    value: string;
    error?: string;
    onChange: (age: string) => void;
    onOpen: () => void;
}) {
    const [draft, setDraft] = useState<string | null>(null);

    return (
        <>
            {Platform.OS === "ios" ? (
                <TouchableOpacity
                    accessibilityLabel="Age"
                    accessibilityRole="button"
                    accessibilityValue={{text: value || "Select"}}
                    onPress={() => {
                        onOpen();
                        setDraft(value || signupAges[0]);
                    }}
                    style={[styles.trigger, error && styles.error]}
                >
                    <Text style={[styles.text, !value && styles.placeholder]}>{value || "Select"}</Text>
                    <ChevronDown color={perk.ink} size={17} />
                </TouchableOpacity>
            ) : (
                <View style={error && styles.androidError} onTouchStart={onOpen}>
                    <Picker selectedValue={value} onValueChange={onChange}>
                        <Picker.Item label="Select age" value="" enabled={false} />
                        {ageItems}
                    </Picker>
                </View>
            )}
            {error ? <FieldError message={error} /> : null}
            {draft !== null ? (
                <Modal transparent animationType="slide" onRequestClose={() => setDraft(null)}>
                    <View style={styles.backdrop}>
                        <SafeAreaView edges={["bottom"]} style={styles.sheet}>
                            <View style={styles.toolbar}>
                                <TouchableOpacity accessibilityRole="button" onPress={() => setDraft(null)}>
                                    <Text style={styles.action}>Cancel</Text>
                                </TouchableOpacity>
                                <Text accessibilityRole="header" style={styles.text}>Age</Text>
                                <TouchableOpacity
                                    accessibilityRole="button"
                                    onPress={() => {
                                        onChange(draft);
                                        setDraft(null);
                                    }}
                                >
                                    <Text style={styles.action}>Done</Text>
                                </TouchableOpacity>
                            </View>
                            <Picker<string>
                                selectedValue={draft}
                                onValueChange={setDraft}
                            >
                                {ageItems}
                            </Picker>
                        </SafeAreaView>
                    </View>
                </Modal>
            ) : null}
        </>
    );
}

const styles = StyleSheet.create({
    androidError: {borderBottomColor: perk.coralDeep, borderBottomWidth: 1},
    error: {borderColor: perk.coralDeep},
    trigger: {alignItems: "center", borderColor: perk.rule16, borderRadius: 12, borderWidth: 1, minHeight: 52, flexDirection: "row", justifyContent: "space-between", paddingHorizontal: 14},
    text: {color: perk.ink, fontSize: 16},
    placeholder: {color: perk.mute},
    backdrop: {backgroundColor: perk.rule16, flex: 1, justifyContent: "flex-end"},
    sheet: {backgroundColor: perk.card, borderTopLeftRadius: 16, borderTopRightRadius: 16},
    toolbar: {alignItems: "center", flexDirection: "row", justifyContent: "space-between"},
    action: {color: perk.ink, fontSize: 16, fontWeight: "600", padding: 16},
});
