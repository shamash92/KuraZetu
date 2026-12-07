import "../../landing-pages/landing.css";
import "../signup/auth.css";

import {ArrowLeft, ArrowRight} from "lucide-react";
import {Alert, AlertDescription} from "@/src/@/components/ui/alert";
import {Button} from "@/src/@/components/ui/button";
import {Input} from "@/src/@/components/ui/input";
import {Label} from "@/src/@/components/ui/label";
import {OTPInput} from "@/src/@/components/ui/otp-input";
import {PhoneInput, nationalDigits} from "@/src/@/components/ui/phone-input";
import {Heading, Text} from "@/src/@/components/ui/typography";
import React, {useEffect, useRef, useState} from "react";
import {useSearchParams} from "react-router-dom";

import {
    completePasswordReset,
    getPasswordResetPhonePrefill,
    PhoneVerificationRequestError,
    startPasswordResetVerification,
    verifyPhoneCode,
} from "../../api/phoneVerification";

type Challenge = {
    id: string;
    expiresAt: number;
};

type Step = "phone" | "code" | "password" | "complete";

function useSecondsUntil(deadline: number | null) {
    const [now, setNow] = useState(() => Date.now());

    useEffect(() => {
        if (!deadline) return;
        const timer = window.setInterval(() => setNow(Date.now()), 1000);
        return () => window.clearInterval(timer);
    }, [deadline]);

    return deadline ? Math.max(0, Math.ceil((deadline - now) / 1000)) : null;
}

function clock(seconds: number) {
    return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function maskedPhone(phoneDigits: string) {
    return `+254 ••• ••• ${phoneDigits.slice(-3)}`;
}

function PageTitle({title, lede}: {title: string; lede?: React.ReactNode}) {
    return (
        <div className="grid gap-2 text-center text-balance">
            <Heading as="h1" size="headline">
                {title}
            </Heading>
            {lede && (
                <Text size="lede" className="text-muted-foreground">
                    {lede}
                </Text>
            )}
        </div>
    );
}

function FormError({message}: {message: string | null}) {
    if (!message) return null;
    return (
        <Alert variant="destructive">
            <AlertDescription>{message}</AlertDescription>
        </Alert>
    );
}

export default function PasswordReset() {
    const [searchParams] = useSearchParams();
    const phoneVerificationRequired = searchParams.get("reason") === "phone_unverified";
    const [step, setStep] = useState<Step>("phone");
    const [phoneDigits, setPhoneDigits] = useState("");
    const [challenge, setChallenge] = useState<Challenge | null>(null);
    const [code, setCode] = useState("");
    const [verificationTicket, setVerificationTicket] = useState<string | null>(null);
    const [newPassword, setNewPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [isSending, setIsSending] = useState(false);
    const [isVerifying, setIsVerifying] = useState(false);
    const [isResetting, setIsResetting] = useState(false);
    const phoneInput = useRef<HTMLInputElement>(null);
    const codeInput = useRef<HTMLInputElement>(null);
    const secondsUntilExpiry = useSecondsUntil(challenge?.expiresAt ?? null);
    const hasExpired = secondsUntilExpiry === 0;

    useEffect(() => {
        if (step === "phone") phoneInput.current?.focus();
        if (step === "code") codeInput.current?.focus();
    }, [step]);

    useEffect(() => {
        if (!phoneVerificationRequired) return;
        let current = true;

        async function prefillPhoneNumber() {
            const phoneNumber = await getPasswordResetPhonePrefill();
            if (current && phoneNumber) setPhoneDigits(nationalDigits(phoneNumber));
        }

        void prefillPhoneNumber();
        return () => {
            current = false;
        };
    }, [phoneVerificationRequired]);

    const sendCode = async () => {
        if (phoneDigits.length !== 9) {
            setError("Enter the nine digits after +254.");
            return;
        }

        setIsSending(true);
        setError(null);
        try {
            const result = await startPasswordResetVerification(`+254${phoneDigits}`);
            setChallenge({
                id: result.challenge_id,
                expiresAt: Date.now() + result.expires_in_seconds * 1000,
            });
            setCode("");
            setStep("code");
        } catch (requestError) {
            setError((requestError as PhoneVerificationRequestError).message);
        } finally {
            setIsSending(false);
        }
    };

    const verifyCode = async () => {
        if (!challenge || code.length !== 6) {
            setError("Enter the six-digit code from your SMS.");
            return;
        }
        if (hasExpired) {
            setError("That code has expired. Send a new one to continue.");
            return;
        }

        setIsVerifying(true);
        setError(null);
        try {
            const result = await verifyPhoneCode(challenge.id, code);
            if (result.outcome !== "verified") {
                setError("This verification cannot reset your password. Start again.");
                return;
            }
            setVerificationTicket(result.verification_ticket);
            setStep("password");
        } catch (requestError) {
            setError((requestError as PhoneVerificationRequestError).message);
        } finally {
            setIsVerifying(false);
        }
    };

    const resetPassword = async () => {
        if (!verificationTicket) {
            setError("This verification has expired. Start again.");
            setStep("phone");
            return;
        }
        if (newPassword !== confirmPassword) {
            setError("The passwords don’t match.");
            return;
        }

        setIsResetting(true);
        setError(null);
        try {
            await completePasswordReset(verificationTicket, newPassword);
            setVerificationTicket(null);
            setStep("complete");
        } catch (requestError) {
            setError((requestError as PhoneVerificationRequestError).message);
        } finally {
            setIsResetting(false);
        }
    };

    const startAgain = () => {
        setChallenge(null);
        setCode("");
        setVerificationTicket(null);
        setNewPassword("");
        setConfirmPassword("");
        setError(null);
        setStep("phone");
    };

    return (
        <div className="kz-auth">
            <main className="mx-auto grid w-full max-w-[430px] gap-8 px-5 pt-14 pb-12">
                {step === "complete" ? (
                    <>
                        <PageTitle title="Password updated." />
                        <Button asChild className="w-full">
                            <a href="/accounts/login/">
                                Sign in
                                <ArrowRight aria-hidden="true" />
                            </a>
                        </Button>
                    </>
                ) : step === "password" ? (
                    <>
                        <PageTitle
                            title="Set a new password."
                            lede="Choose a password you do not use elsewhere."
                        />
                        <form
                            className="grid gap-5"
                            onSubmit={(event) => {
                                event.preventDefault();
                                void resetPassword();
                            }}
                        >
                            <div className="grid gap-2">
                                <Label htmlFor="new-password">New password</Label>
                                <Input
                                    id="new-password"
                                    autoComplete="new-password"
                                    onChange={(event) => setNewPassword(event.target.value)}
                                    type="password"
                                    value={newPassword}
                                />
                            </div>
                            <div className="grid gap-2">
                                <Label htmlFor="confirm-new-password">
                                    Confirm new password
                                </Label>
                                <Input
                                    id="confirm-new-password"
                                    autoComplete="new-password"
                                    onChange={(event) => setConfirmPassword(event.target.value)}
                                    type="password"
                                    value={confirmPassword}
                                />
                            </div>
                            <FormError message={error} />
                            <Button
                                className="w-full"
                                disabled={isResetting || !newPassword || !confirmPassword}
                                type="submit"
                            >
                                {isResetting ? "Updating…" : "Update password"}
                                <ArrowRight aria-hidden="true" />
                            </Button>
                        </form>
                    </>
                ) : step === "code" ? (
                    <>
                        <PageTitle
                            title="Check your messages."
                            lede={
                                <>
                                    Sent to{" "}
                                    <span className="whitespace-nowrap">
                                        {maskedPhone(phoneDigits)}
                                    </span>
                                    .
                                </>
                            }
                        />
                        <form
                            className="grid gap-5"
                            onSubmit={(event) => {
                                event.preventDefault();
                                void verifyCode();
                            }}
                        >
                            <OTPInput
                                id="reset-otp-code"
                                ref={codeInput}
                                value={code}
                                onChange={setCode}
                                hint={
                                    hasExpired ? (
                                        "This code has expired. Resend a new one below."
                                    ) : (
                                        <span className="tabular-nums">
                                            Expires in {clock(secondsUntilExpiry ?? 0)}.
                                        </span>
                                    )
                                }
                            />
                            <FormError message={error} />
                            <Button
                                className="w-full"
                                disabled={isVerifying || code.length !== 6 || hasExpired}
                                type="submit"
                            >
                                {isVerifying ? "Verifying…" : "Verify code"}
                                <ArrowRight aria-hidden="true" />
                            </Button>
                        </form>
                        <div className="flex justify-between gap-4">
                            <Button
                                variant="link"
                                disabled={isSending || !hasExpired}
                                onClick={() => void sendCode()}
                                type="button"
                            >
                                {isSending ? "Sending…" : "Resend code"}
                            </Button>
                            <Button variant="link" onClick={startAgain} type="button">
                                Change number
                            </Button>
                        </div>
                    </>
                ) : (
                    <>
                        <PageTitle
                            title={
                                phoneVerificationRequired
                                    ? "Verify your phone."
                                    : "Reset your password."
                            }
                            lede={
                                phoneVerificationRequired
                                    ? "We’ll text a six-digit code, then you’ll set a new password."
                                    : "We’ll text a six-digit code if this number has an account."
                            }
                        />
                        <form
                            className="grid gap-5"
                            onSubmit={(event) => {
                                event.preventDefault();
                                void sendCode();
                            }}
                        >
                            <PhoneInput
                                id="reset-phone-number"
                                label="Phone number"
                                required={false}
                                pattern={undefined}
                                ref={phoneInput}
                                value={phoneDigits}
                                onChange={setPhoneDigits}
                            />
                            <FormError message={error} />
                            <Button className="w-full" disabled={isSending} type="submit">
                                {isSending ? "Sending…" : "Send code"}
                                <ArrowRight aria-hidden="true" />
                            </Button>
                        </form>
                        <Button asChild variant="outline" className="w-full">
                            <a href="/accounts/login/">
                                <ArrowLeft aria-hidden="true" />
                                Back to sign in
                            </a>
                        </Button>
                    </>
                )}
            </main>
        </div>
    );
}
