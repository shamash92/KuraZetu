import {StyleSheet, View} from "react-native";
import Animated, {cubicBezier, useReducedMotion} from "react-native-reanimated";
import Svg, {Circle, G, Path, Rect, Text} from "react-native-svg";

import {perk} from "@/app/_utils/colors";
import {BRACKET_COLOR} from "@/components/resultsForm/camera/FramingBracket";

const ALIGN_PAPER = {
    animationName: {
        from: {transform: [{rotate: "-12deg"}, {scale: 0.72}]},
        to: {transform: [{rotate: "0deg"}, {scale: 1}]},
    },
    animationDuration: 900,
    animationTimingFunction: cubicBezier(0.77, 0, 0.175, 1),
} as const;

function FormSheet({formName}: {formName: string}) {
    return (
        <Svg width="100%" height="100%" viewBox="0 0 260 320">
            <Rect x={40} y={33} width={180} height={254} rx={3} fill={perk.card} />
            <Text x={54} y={61} fontSize={15} fontWeight="bold" fill={perk.ink}>
                {formName}
            </Text>
            <Path d="M54 72h85 M54 79h58" stroke={perk.mute2} strokeWidth={3} />
            <G transform="translate(174 47)" fill={perk.ink}>
                <Path d="M0 0h12v12H0z M20 0h12v12H20z M0 20h12v12H0z" />
                <Path d="M3 3h6v6H3z M23 3h6v6h-6z M3 23h6v6H3z" fill={perk.card} />
                <Path d="M14 0h3v7h-3z M0 14h7v3H0z M10 14h12v4H10z M25 14h7v7h-3v-4h-4z M15 20h4v8h-4z M22 21h4v5h-4z M21 29h11v3H21z" />
            </G>
            <Rect x={54} y={94} width={152} height={16} fill={perk.inkSoft} />
            <G stroke={perk.mute2} fill="none">
                <Path d="M54 110v114h152V110 M166 110v114" />
                {[119, 138, 157, 176, 195, 214].map((y, index) => (
                    <G key={y}>
                        <Path d={`M54 ${y + 10}h152`} />
                        <Path d={`M62 ${y}h${index % 2 ? 64 : 85}`} strokeWidth={3} />
                    </G>
                ))}
            </G>
            <G fill="none" stroke={perk.periwinkleDeep} strokeWidth={1.8}>
                <Path d="M55 260q25-36 14-5t14-6l-4 12q6-13 10-5t12-3l18-2" />
                <Circle cx={179} cy={251} r={19} />
                <Circle cx={179} cy={251} r={15} />
                <Path d="M169 254l20-6 M172 258l16-5" />
            </G>
        </Svg>
    );
}

export function CaptureTipArt({formName}: {formName: string}) {
    const reduceMotion = useReducedMotion();

    return (
        <View
            style={styles.viewfinder}
            accessibilityElementsHidden
            importantForAccessibility="no-hide-descendants"
        >
            <Animated.View style={[StyleSheet.absoluteFill, !reduceMotion && ALIGN_PAPER]}>
                <FormSheet formName={formName} />
            </Animated.View>
            <Svg width="100%" height="100%" viewBox="0 0 260 320">
                <Path
                    d="M27 52V28Q27 20 35 20H59 M201 20H225Q233 20 233 28V52 M233 268V292Q233 300 225 300H201 M59 300H35Q27 300 27 292V268"
                    stroke={BRACKET_COLOR.steady}
                    strokeWidth={5}
                    strokeLinecap="round"
                    fill="none"
                />
            </Svg>
        </View>
    );
}

const styles = StyleSheet.create({
    viewfinder: {
        flex: 1,
        borderRadius: 24,
        backgroundColor: perk.inkSoft,
        overflow: "hidden",
    },
});
