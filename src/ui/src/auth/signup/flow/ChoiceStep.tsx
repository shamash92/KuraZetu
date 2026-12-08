import {ArrowRight} from "lucide-react";
import {Button} from "@/src/@/components/ui/button";
import {
    Card,
    CardDescription,
    CardFooter,
    CardHeader,
    CardTitle,
} from "@/src/@/components/ui/card";
import {Heading} from "@/src/@/components/ui/typography";

import React from "react";

interface ChoiceStepProps {
    onStart: () => void;
}

export default function ChoiceStep({onStart}: ChoiceStepProps) {
    return (
        <div className="welcome">
            <Heading as="h1" size="display" className="max-w-[14ch] text-balance">
                Help verify the results.
            </Heading>
            <div className="mt-12 grid w-full max-w-[800px] gap-4 text-left md:grid-cols-[1.3fr_1fr]">
                <Card>
                    <CardHeader>
                        <CardTitle>Create an account</CardTitle>
                        <CardDescription className="text-pretty">
                            Choose your polling centre, confirm your phone number and
                            set a password.
                        </CardDescription>
                    </CardHeader>
                    <CardFooter className="mt-auto">
                        <Button type="button" onClick={onStart}>
                            Create account
                            <ArrowRight aria-hidden="true" />
                        </Button>
                    </CardFooter>
                </Card>

                <Card>
                    <CardHeader>
                        <CardTitle>Already have an account?</CardTitle>
                    </CardHeader>
                    <CardFooter className="mt-auto">
                        <Button asChild variant="outline">
                            <a href="/accounts/login/">
                                Sign in
                                <ArrowRight aria-hidden="true" />
                            </a>
                        </Button>
                    </CardFooter>
                </Card>
            </div>
        </div>
    );
}
