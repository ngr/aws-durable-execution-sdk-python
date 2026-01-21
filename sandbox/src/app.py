import time

from aws_durable_execution_sdk_python import durable_execution, durable_step
from aws_durable_execution_sdk_python.config import Duration
from aws_lambda_powertools import Logger

logger = Logger()


class Processor:
    def __init__(self):
        """Do some warmup for the Lambda sandbox. Initialize custom heavy clients."""
        self.counter = 0
        time.sleep(10)

    def __call__(self, event: dict, **kwargs) -> dict:
        logger.info("Executing __call__", extra={"event": event})

        _ = self.must_run_anyway()

        global_vars.lambda_context.step(self.one())

        logger.info("Waiting for something to happen between steps")
        global_vars.lambda_context.wait(Duration.from_seconds(5))

        global_vars.lambda_context.step(self.two())

        result = self.counter

        self.__cleanup()

        return {"result": result, "some_other": self.some_other_counter}

    def __cleanup(self):
        """Must be well documented not to forget, but exactly the same as without durable function."""
        logger.info("Finished and resetting counter")
        self.counter = 0

    def must_run_anyway(self):
        logger.info("Executing must_run_anyway")
        self.some_other_counter = 42

    @durable_step
    def one(_, self):
        logger.info("Executing some long step one, current counter: %s", self.counter)
        time.sleep(3)
        self.counter += 1

    @durable_step
    def two(_, self):
        logger.info("Executing some long step two, current counter: %s", self.counter)
        time.sleep(3)
        self.counter += 1


# Global lambda processor placeholder
_processor = None

# Global lambda context placeholder
_lambda_context = None


class LambdaGlobals:
    def __init__(self):
        """
        Reset the lambda context for every reinitialization.
        The Processor may stay alive in the scope of Lambda container, but the context is unique per invocation.
        The Lambda Globals should also be reset by `get_lambda_handler` method.
        """
        global _lambda_context
        _lambda_context = None

    @property
    def lambda_context(self):
        global _lambda_context
        return _lambda_context

    @lambda_context.setter
    def lambda_context(self, val):
        global _lambda_context
        _lambda_context = val

    @property
    def processor(self):
        global _processor
        return _processor

    @processor.setter
    def processor(self, val):
        global _processor
        _processor = val


def get_lambda_handler(processor_class, global_vars):
    """Return a reference to the entry point of the lambda function."""

    @durable_execution
    def lambda_handler(event, context):
        """Entry point for the durable lambda function."""

        # Store durable context in global_vars for access in Processor
        global_vars.lambda_context = context

        if global_vars.processor is None:
            global_vars.processor = processor_class()

        return global_vars.processor(event)

    return lambda_handler


global_vars = LambdaGlobals()
lambda_handler = get_lambda_handler(Processor, global_vars)
